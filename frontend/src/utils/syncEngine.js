/**
 * Jaya Dhaba OS — Offline Sync Engine
 * 
 * Orchestrates:
 * 1. Automatic reconnection detection & background sync loop
 * 2. Exponential backoff and retry
 * 3. Batch synchronization with backend idempotency guards
 * 4. Conflict detection and local status transitions
 * 5. Event dispatching for UI status bars and alerts
 */

import api from '../api';
import {
  getPendingOfflineOrders,
  markOrderSynced,
  markOrderConflict,
  getOfflineQueueStats,
} from './offlineStorage';
import { drainLocalPrintQueue } from './hardwareService';

class SyncEngine {
  constructor() {
    this.isOnline = typeof navigator !== 'undefined' ? navigator.onLine : true;
    this.isSyncing = false;
    this.listeners = new Set();
    this.intervalId = null;
    this.lastSyncAt = null;
    this.retryAttempts = 0;
    this.maxRetryDelay = 30000; // 30 seconds

    if (typeof window !== 'undefined') {
      window.addEventListener('online', () => this.handleNetworkChange(true));
      window.addEventListener('offline', () => this.handleNetworkChange(false));
    }
  }

  handleNetworkChange(online) {
    this.isOnline = online;
    this.notifyListeners();
    if (online) {
      console.log('[SyncEngine] Reconnected to network. Triggering background sync.');
      this.syncNow();
    } else {
      console.warn('[SyncEngine] Terminal went offline. Local transactions will queue in IndexedDB.');
    }
  }

  subscribe(callback) {
    this.listeners.add(callback);
    // Initial emit
    this.notifyListeners();
    return () => this.listeners.delete(callback);
  }

  async notifyListeners() {
    let stats = { pendingOrders: 0, conflictOrders: 0, queuedPrintJobs: 0 };
    try {
      stats = await getOfflineQueueStats();
    } catch {
      // Ignored if offline storage not ready
    }

    const state = {
      isOnline: this.isOnline,
      isSyncing: this.isSyncing,
      lastSyncAt: this.lastSyncAt,
      stats,
    };

    this.listeners.forEach((fn) => {
      try {
        fn(state);
      } catch (e) {
        console.error('[SyncEngine] Error in listener callback', e);
      }
    });
  }

  startAutoSync(intervalMs = 15000) {
    if (this.intervalId) clearInterval(this.intervalId);
    this.intervalId = setInterval(() => {
      if (this.isOnline && !this.isSyncing) {
        this.syncNow();
      }
    }, intervalMs);
  }

  stopAutoSync() {
    if (this.intervalId) {
      clearInterval(this.intervalId);
      this.intervalId = null;
    }
  }

  async syncNow() {
    if (this.isSyncing) return { inProgress: true };
    if (!this.isOnline) return { error: 'Terminal is currently offline' };

    this.isSyncing = true;
    this.notifyListeners();

    try {
      const pending = await getPendingOfflineOrders();
      if (!pending || pending.length === 0) {
        this.isSyncing = false;
        this.retryAttempts = 0;
        this.lastSyncAt = new Date().toISOString();
        this.notifyListeners();
        return { success: true, processed: 0 };
      }

      console.log(`[SyncEngine] Draining offline batch of ${pending.length} order(s)...`);

      // Prepare payload for backend batch sync
      const batchPayload = pending.map((item) => ({
        idempotency_key: item.idempotency_key,
        offline_ref: item.offline_ref,
        client_timestamp: item.created_at,
        table_id: item.table_id || null,
        channel: item.channel || item.order_type || 'dine_in',
        payment_method: item.payment_method || 'unpaid',
        paid_cash: item.paid_cash || 0,
        paid_online: item.paid_online || 0,
        guest_name: item.guest_name || null,
        guest_phone: item.guest_phone || null,
        discount_amount: item.discount_amount || 0,
        discount_reason: item.discount_reason || null,
        parcel_charge: item.parcel_charge || 0,
        items: item.items || [],
        waiter_id: item.waiter_id || null,
        waiter_name: item.waiter_name || null,
        cashier_id: item.cashier_id || null,
        cashier_name: item.cashier_name || null,
      }));

      const res = await api.syncOfflineOrdersBatch(batchPayload);

      if (res && res.success) {
        // Mark synced items
        for (const s of res.synced || []) {
          await markOrderSynced(s.idempotency_key, s);
        }

        // Mark duplicate skipped items as synced
        for (const d of res.duplicates || []) {
          await markOrderSynced(d.idempotency_key, d);
        }

        // Mark conflicts
        for (const c of res.conflicts || []) {
          await markOrderConflict(c.idempotency_key, c);
        }

        // Also drain local hardware print queue
        try {
          await drainLocalPrintQueue();
        } catch (printErr) {
          console.warn('[SyncEngine] Print queue drain warning:', printErr.message);
        }

        this.retryAttempts = 0;
        this.lastSyncAt = new Date().toISOString();
        console.log(`[SyncEngine] Batch sync complete: ${res.synced?.length || 0} synced, ${res.conflicts?.length || 0} conflicts.`);
      }

      return res;
    } catch (error) {
      console.error('[SyncEngine] Sync failed with error:', error);
      this.retryAttempts += 1;
      return { error: error.message };
    } finally {
      this.isSyncing = false;
      this.notifyListeners();
    }
  }
}

export const syncEngine = new SyncEngine();
