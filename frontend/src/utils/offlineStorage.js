/**
 * Jaya Dhaba OS — Offline Storage Engine (IndexedDB)
 * 
 * Provides local durability for:
 * 1. Offline menu cache (categories, items, portions, modifiers)
 * 2. Offline order transaction queue (idempotent mutations)
 * 3. Offline KOT tickets
 * 4. Persistent hardware print queue (ESC/POS thermal jobs)
 */

const DB_NAME = 'JayaDhabaOfflineDB';
const DB_VERSION = 1;

let dbPromise = null;

export function openOfflineDB() {
  if (dbPromise) return dbPromise;

  dbPromise = new Promise((resolve, reject) => {
    if (typeof window === 'undefined' || !window.indexedDB) {
      resolve(null);
      return;
    }

    const request = window.indexedDB.open(DB_NAME, DB_VERSION);

    request.onupgradeneeded = (event) => {
      const db = event.target.result;

      // 1. Menu Cache store
      if (!db.objectStoreNames.contains('menu_cache')) {
        db.createObjectStore('menu_cache', { keyPath: 'key' });
      }

      // 2. Offline Orders store
      if (!db.objectStoreNames.contains('offline_orders')) {
        const orderStore = db.createObjectStore('offline_orders', { keyPath: 'idempotency_key' });
        orderStore.createIndex('status', 'status', { unique: false });
        orderStore.createIndex('created_at', 'created_at', { unique: false });
      }

      // 3. Persistent Print Queue store
      if (!db.objectStoreNames.contains('print_queue')) {
        const printStore = db.createObjectStore('print_queue', { keyPath: 'job_id' });
        printStore.createIndex('status', 'status', { unique: false });
        printStore.createIndex('created_at', 'created_at', { unique: false });
      }

      // 4. Sync Metadata store
      if (!db.objectStoreNames.contains('sync_meta')) {
        db.createObjectStore('sync_meta', { keyPath: 'key' });
      }
    };

    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });

  return dbPromise;
}

// ---------------------------------------------------------------------------
// MENU CACHE
// ---------------------------------------------------------------------------

export async function saveMenuCache(menuData) {
  const db = await openOfflineDB();
  if (!db) return;
  return new Promise((resolve, reject) => {
    const tx = db.transaction(['menu_cache'], 'readwrite');
    const store = tx.objectStore('menu_cache');
    store.put({
      key: 'latest_menu',
      data: menuData,
      cached_at: new Date().toISOString(),
    });
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export async function getMenuCache() {
  const db = await openOfflineDB();
  if (!db) return null;
  return new Promise((resolve, reject) => {
    const tx = db.transaction(['menu_cache'], 'readonly');
    const store = tx.objectStore('menu_cache');
    const req = store.get('latest_menu');
    req.onsuccess = () => resolve(req.result ? req.result.data : null);
    req.onerror = () => reject(req.error);
  });
}

// ---------------------------------------------------------------------------
// OFFLINE ORDERS QUEUE
// ---------------------------------------------------------------------------

export async function enqueueOfflineOrder(orderPayload) {
  const db = await openOfflineDB();
  const idempotency_key = orderPayload.idempotency_key || `off-${Date.now()}-${Math.random().toString(36).substring(2, 7)}`;
  const offline_ref = orderPayload.offline_ref || `OFF-${Math.floor(1000 + Math.random() * 9000)}`;

  const record = {
    ...orderPayload,
    idempotency_key,
    offline_ref,
    status: 'PENDING_SYNC', // PENDING_SYNC, SYNCED, CONFLICT
    created_at: new Date().toISOString(),
    attempts: 0,
    last_error: null,
  };

  if (db) {
    await new Promise((resolve, reject) => {
      const tx = db.transaction(['offline_orders'], 'readwrite');
      const store = tx.objectStore('offline_orders');
      store.put(record);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } else {
    // Fallback to localStorage if IndexedDB is disabled
    try {
      const existing = JSON.parse(localStorage.getItem('jd_offline_orders') || '[]');
      existing.push(record);
      localStorage.setItem('jd_offline_orders', JSON.stringify(existing));
    } catch (e) {
      console.warn('localStorage offline order fallback failed', e);
    }
  }

  return record;
}

export async function getPendingOfflineOrders() {
  const db = await openOfflineDB();
  if (!db) {
    try {
      const existing = JSON.parse(localStorage.getItem('jd_offline_orders') || '[]');
      return existing.filter(o => o.status === 'PENDING_SYNC');
    } catch {
      return [];
    }
  }

  return new Promise((resolve, reject) => {
    const tx = db.transaction(['offline_orders'], 'readonly');
    const store = tx.objectStore('offline_orders');
    const req = store.getAll();
    req.onsuccess = () => {
      const all = req.result || [];
      resolve(all.filter(o => o.status === 'PENDING_SYNC'));
    };
    req.onerror = () => reject(req.error);
  });
}

export async function getAllOfflineOrders() {
  const db = await openOfflineDB();
  if (!db) {
    try {
      return JSON.parse(localStorage.getItem('jd_offline_orders') || '[]');
    } catch {
      return [];
    }
  }

  return new Promise((resolve, reject) => {
    const tx = db.transaction(['offline_orders'], 'readonly');
    const store = tx.objectStore('offline_orders');
    const req = store.getAll();
    req.onsuccess = () => resolve(req.result || []);
    req.onerror = () => reject(req.error);
  });
}

export async function markOrderSynced(idempotencyKey, syncResult) {
  const db = await openOfflineDB();
  if (!db) return;

  return new Promise((resolve, reject) => {
    const tx = db.transaction(['offline_orders'], 'readwrite');
    const store = tx.objectStore('offline_orders');
    const req = store.get(idempotencyKey);
    req.onsuccess = () => {
      const record = req.result;
      if (record) {
        record.status = 'SYNCED';
        record.synced_at = new Date().toISOString();
        record.server_order_id = syncResult.order_id;
        record.server_order_number = syncResult.order_number;
        store.put(record);
      }
      tx.oncomplete = () => resolve();
    };
    req.onerror = () => reject(req.error);
  });
}

export async function markOrderConflict(idempotencyKey, conflictDetails) {
  const db = await openOfflineDB();
  if (!db) return;

  return new Promise((resolve, reject) => {
    const tx = db.transaction(['offline_orders'], 'readwrite');
    const store = tx.objectStore('offline_orders');
    const req = store.get(idempotencyKey);
    req.onsuccess = () => {
      const record = req.result;
      if (record) {
        record.status = 'CONFLICT';
        record.conflict_details = conflictDetails;
        store.put(record);
      }
      tx.oncomplete = () => resolve();
    };
    req.onerror = () => reject(req.error);
  });
}

// ---------------------------------------------------------------------------
// PERSISTENT PRINT QUEUE
// ---------------------------------------------------------------------------

export async function enqueuePrintJob(job) {
  const db = await openOfflineDB();
  const job_id = job.job_id || `print-${Date.now()}-${Math.random().toString(36).substring(2, 6)}`;
  const record = {
    job_id,
    printer_id: job.printer_id || null,
    station_id: job.station_id || null,
    order_id: job.order_id || null,
    job_type: job.job_type || 'receipt',
    payload_text: job.payload_text || '',
    status: 'QUEUED', // QUEUED, PRINTED, FAILED
    attempts: 0,
    created_at: new Date().toISOString(),
  };

  if (db) {
    await new Promise((resolve, reject) => {
      const tx = db.transaction(['print_queue'], 'readwrite');
      const store = tx.objectStore('print_queue');
      store.put(record);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  }

  return record;
}

export async function getQueuedPrintJobs() {
  const db = await openOfflineDB();
  if (!db) return [];

  return new Promise((resolve, reject) => {
    const tx = db.transaction(['print_queue'], 'readonly');
    const store = tx.objectStore('print_queue');
    const req = store.getAll();
    req.onsuccess = () => {
      const all = req.result || [];
      resolve(all.filter(j => j.status === 'QUEUED'));
    };
    req.onerror = () => reject(req.error);
  });
}

export async function updateLocalPrintJobStatus(jobId, status, errorMsg = null) {
  const db = await openOfflineDB();
  if (!db) return;

  return new Promise((resolve, reject) => {
    const tx = db.transaction(['print_queue'], 'readwrite');
    const store = tx.objectStore('print_queue');
    const req = store.get(jobId);
    req.onsuccess = () => {
      const job = req.result;
      if (job) {
        job.status = status;
        job.attempts = (job.attempts || 0) + 1;
        if (errorMsg) job.last_error = errorMsg;
        job.updated_at = new Date().toISOString();
        store.put(job);
      }
      tx.oncomplete = () => resolve();
    };
    req.onerror = () => reject(req.error);
  });
}

// ---------------------------------------------------------------------------
// QUEUE STATS & CLEANUP
// ---------------------------------------------------------------------------

export async function getOfflineQueueStats() {
  const [orders, prints] = await Promise.all([
    getAllOfflineOrders(),
    getQueuedPrintJobs(),
  ]);

  const pendingOrders = orders.filter(o => o.status === 'PENDING_SYNC').length;
  const conflictOrders = orders.filter(o => o.status === 'CONFLICT').length;
  const syncedOrders = orders.filter(o => o.status === 'SYNCED').length;

  return {
    pendingOrders,
    conflictOrders,
    syncedOrders,
    totalOrders: orders.length,
    queuedPrintJobs: prints.length,
  };
}

export async function clearSyncedData() {
  const db = await openOfflineDB();
  if (!db) return;

  return new Promise((resolve, reject) => {
    const tx = db.transaction(['offline_orders', 'print_queue'], 'readwrite');
    const orderStore = tx.objectStore('offline_orders');
    const printStore = tx.objectStore('print_queue');

    const reqOrders = orderStore.getAll();
    reqOrders.onsuccess = () => {
      for (const o of reqOrders.result || []) {
        if (o.status === 'SYNCED') {
          orderStore.delete(o.idempotency_key);
        }
      }
    };

    const reqPrints = printStore.getAll();
    reqPrints.onsuccess = () => {
      for (const p of reqPrints.result || []) {
        if (p.status === 'PRINTED') {
          printStore.delete(p.job_id);
        }
      }
    };

    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}
