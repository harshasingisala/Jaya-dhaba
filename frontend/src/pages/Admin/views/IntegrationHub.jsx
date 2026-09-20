import React, { useState, useEffect } from 'react';
import {
  Key,
  Webhook,
  RefreshCw,
  Plus,
  Trash2,
  Copy,
  CheckCircle2,
  AlertTriangle,
  Send,
  ShieldCheck,
  Globe,
  Radio,
  ExternalLink,
  Code2,
  Check,
  RotateCcw
} from 'lucide-react';
import { api } from '../../../api';

export default function IntegrationHub() {
  const [activeTab, setActiveTab] = useState('webhooks');
  const [loading, setLoading] = useState(false);
  const [feedback, setFeedback] = useState(null);

  // API Keys state
  const [apiKeys, setApiKeys] = useState([]);
  const [showKeyModal, setShowKeyModal] = useState(false);
  const [keyName, setKeyName] = useState('');
  const [keyScopes, setKeyScopes] = useState(['orders:read', 'inventory:sync']);
  const [generatedKey, setGeneratedKey] = useState(null);
  const [copiedKey, setCopiedKey] = useState(false);

  // Webhooks state
  const [webhooks, setWebhooks] = useState([]);
  const [showWebhookModal, setShowWebhookModal] = useState(false);
  const [targetUrl, setTargetUrl] = useState('');
  const [selectedEvents, setSelectedEvents] = useState(['order.created']);
  const [customSecret, setCustomSecret] = useState('');

  // Deliveries state
  const [deliveries, setDeliveries] = useState([]);
  const [deliveryFilter, setDeliveryFilter] = useState('');

  // Channels state
  const [channels, setChannels] = useState([]);

  const availableScopes = [
    { id: 'orders:read', label: 'Read Orders & KOT' },
    { id: 'orders:write', label: 'Create & Update Orders' },
    { id: 'inventory:sync', label: 'Sync Stock & Ingredients' },
    { id: 'finance:read', label: 'Read Financial Ledgers' },
    { id: 'menu:sync', label: 'Update Menu & Prices' },
  ];

  const availableEvents = [
    { id: 'order.created', label: 'order.created (New Order Placed)' },
    { id: 'order.updated', label: 'order.updated (Status changed)' },
    { id: 'inventory.depleted', label: 'inventory.depleted (Low stock warning)' },
    { id: 'settlement.reconciled', label: 'settlement.reconciled (Payout reconciled)' },
  ];

  const loadData = async () => {
    setLoading(true);
    try {
      const [keysRes, hooksRes, delivRes, chansRes] = await Promise.allSettled([
        api.getApiKeys(),
        api.getWebhooks(),
        api.getWebhookDeliveries(),
        api.getAggregatorChannels(),
      ]);

      if (keysRes.status === 'fulfilled' && keysRes.value?.api_keys) {
        setApiKeys(keysRes.value.api_keys);
      }
      if (hooksRes.status === 'fulfilled' && hooksRes.value?.subscriptions) {
        setWebhooks(hooksRes.value.subscriptions);
      }
      if (delivRes.status === 'fulfilled' && delivRes.value?.deliveries) {
        setDeliveries(delivRes.value.deliveries);
      }
      if (chansRes.status === 'fulfilled' && chansRes.value?.channels) {
        setChannels(chansRes.value.channels);
      }
    } catch (err) {
      console.error('Error loading integration data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCreateApiKey = async (e) => {
    e.preventDefault();
    if (!keyName) return;
    try {
      const res = await api.createApiKey({ name: keyName, scopes: keyScopes });
      if (res?.api_key) {
        setGeneratedKey(res.api_key);
        setKeyName('');
        setKeyScopes(['orders:read', 'inventory:sync']);
        loadData();
      }
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Failed to create API key' });
    }
  };

  const handleRevokeApiKey = async (id) => {
    if (!window.confirm('Are you sure you want to revoke this API key? This action is immediate and cannot be undone.')) return;
    try {
      await api.revokeApiKey(id);
      setFeedback({ type: 'success', message: 'API key revoked successfully' });
      loadData();
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Failed to revoke key' });
    }
  };

  const handleCreateWebhook = async (e) => {
    e.preventDefault();
    if (!targetUrl) return;
    try {
      await api.createWebhook({
        target_url: targetUrl,
        events: selectedEvents,
        secret: customSecret || undefined,
      });
      setShowWebhookModal(false);
      setTargetUrl('');
      setCustomSecret('');
      setSelectedEvents(['order.created']);
      setFeedback({ type: 'success', message: 'Webhook subscription registered' });
      loadData();
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Failed to create webhook' });
    }
  };

  const handleDeleteWebhook = async (id) => {
    if (!window.confirm('Deactivate this webhook subscription?')) return;
    try {
      await api.deleteWebhook(id);
      setFeedback({ type: 'success', message: 'Webhook deactivated' });
      loadData();
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Failed to delete webhook' });
    }
  };

  const handleTestDispatch = async (eventType) => {
    try {
      const res = await api.testDispatchWebhook({
        event_type: eventType || 'order.created',
        payload: {
          event: eventType || 'order.created',
          order_id: 'TEST-' + Math.floor(Math.random() * 10000),
          amount: 499.0,
          source: 'Developer Test Sandbox',
          timestamp: new Date().toISOString(),
        },
        simulate_success: true,
      });
      setFeedback({
        type: 'success',
        message: `Dispatched test event to ${res.dispatched_count} active webhook endpoint(s)`,
      });
      loadData();
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Test dispatch failed' });
    }
  };

  const handleRedeliver = async (deliveryId) => {
    try {
      const res = await api.redeliverWebhook(deliveryId, { simulate_success: true });
      setFeedback({
        type: 'success',
        message: `Redelivery attempt ${res?.delivery?.attempt_count} completed (${res?.delivery?.status})`,
      });
      loadData();
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Redelivery failed' });
    }
  };

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    setCopiedKey(true);
    setTimeout(() => setCopiedKey(false), 3000);
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-gray-200 dark:border-gray-800 pb-5">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-gray-900 dark:text-white">
              Integration Platform & Webhook Hub
            </h1>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-indigo-100 text-indigo-800 dark:bg-indigo-900/40 dark:text-indigo-300">
              Phase 4.9
            </span>
          </div>
          <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
            Manage developer API tokens, outbound webhook delivery pipelines, and omnichannel aggregator contracts.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={loadData}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-medium rounded-lg border border-gray-300 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-800 text-gray-700 dark:text-gray-200 transition-colors"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          {activeTab === 'api-keys' && (
            <button
              onClick={() => { setShowKeyModal(true); setGeneratedKey(null); }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-sm font-medium rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white shadow-sm transition-colors"
            >
              <Plus className="w-4 h-4" />
              New API Key
            </button>
          )}
          {activeTab === 'webhooks' && (
            <button
              onClick={() => setShowWebhookModal(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-sm font-medium rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white shadow-sm transition-colors"
            >
              <Plus className="w-4 h-4" />
              Register Webhook
            </button>
          )}
        </div>
      </div>

      {/* Feedback Alert */}
      {feedback && (
        <div
          className={`p-4 rounded-lg flex items-center justify-between text-sm ${
            feedback.type === 'error'
              ? 'bg-rose-50 text-rose-800 dark:bg-rose-950/40 dark:text-rose-300 border border-rose-200 dark:border-rose-900'
              : 'bg-emerald-50 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-900'
          }`}
        >
          <div className="flex items-center gap-2">
            {feedback.type === 'error' ? <AlertTriangle className="w-4 h-4" /> : <CheckCircle2 className="w-4 h-4" />}
            <span>{feedback.message}</span>
          </div>
          <button onClick={() => setFeedback(null)} className="text-xs underline font-medium">
            Dismiss
          </button>
        </div>
      )}

      {/* Tabs */}
      <div className="flex border-b border-gray-200 dark:border-gray-800 gap-6">
        {[
          { id: 'webhooks', label: 'Outbound Webhooks', icon: Webhook, count: webhooks.length },
          { id: 'deliveries', label: 'Delivery Logs & Retries', icon: Send, count: deliveries.length },
          { id: 'api-keys', label: 'Developer API Keys', icon: Key, count: apiKeys.length },
          { id: 'aggregators', label: 'Aggregator Adapters', icon: Globe, count: channels.length || 5 },
        ].map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 pb-3 text-sm font-medium border-b-2 transition-colors ${
                isActive
                  ? 'border-indigo-600 text-indigo-600 dark:text-indigo-400 dark:border-indigo-400'
                  : 'border-transparent text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200'
              }`}
            >
              <Icon className="w-4 h-4" />
              <span>{tab.label}</span>
              {tab.count !== undefined && (
                <span className={`px-2 py-0.5 rounded-full text-xs ${
                  isActive
                    ? 'bg-indigo-100 text-indigo-700 dark:bg-indigo-900/60 dark:text-indigo-300'
                    : 'bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-400'
                }`}>
                  {tab.count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* TAB 1: OUTBOUND WEBHOOKS */}
      {activeTab === 'webhooks' && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Active Subscriptions</h2>
              <p className="text-xs text-gray-500 dark:text-gray-400">
                Events dispatched to external HTTPS endpoints signed with HMAC-SHA256 and replay protection headers.
              </p>
            </div>
            <button
              onClick={() => handleTestDispatch('order.created')}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-md border border-indigo-200 dark:border-indigo-800 bg-indigo-50 dark:bg-indigo-950/40 text-indigo-700 dark:text-indigo-300 hover:bg-indigo-100"
            >
              <Send className="w-3.5 h-3.5" />
              Fire Test Event (order.created)
            </button>
          </div>

          {webhooks.length === 0 ? (
            <div className="text-center py-12 border-2 border-dashed border-gray-200 dark:border-gray-800 rounded-xl">
              <Webhook className="w-10 h-10 mx-auto text-gray-400 mb-3" />
              <p className="text-sm font-medium text-gray-900 dark:text-gray-200">No webhook subscriptions registered</p>
              <p className="text-xs text-gray-500 dark:text-gray-400 mt-1 max-w-sm mx-auto">
                Subscribe external ERP, accounting, or third-party platforms to live order and inventory events.
              </p>
              <button
                onClick={() => setShowWebhookModal(true)}
                className="mt-4 px-4 py-2 text-sm font-medium bg-indigo-600 text-white rounded-lg hover:bg-indigo-700"
              >
                Create Webhook
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4">
              {webhooks.map((sub) => (
                <div
                  key={sub.id}
                  className="p-4 rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900/60 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4"
                >
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-semibold text-gray-900 dark:text-gray-100">
                        {sub.target_url}
                      </span>
                      <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                        sub.is_active
                          ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                          : 'bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-400'
                      }`}>
                        {sub.is_active ? 'Active' : 'Disabled'}
                      </span>
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-xs text-gray-500 dark:text-gray-400 mr-1">Events:</span>
                      {(sub.subscribed_events || []).map((ev) => (
                        <span
                          key={ev}
                          className="px-2 py-0.5 rounded text-xs font-mono bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300"
                        >
                          {ev}
                        </span>
                      ))}
                    </div>
                    <p className="text-xs text-gray-400">
                      Created: {new Date(sub.created_at).toLocaleString()} • Signature: HMAC-SHA256
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handleTestDispatch((sub.subscribed_events && sub.subscribed_events[0]) || 'order.created')}
                      className="px-3 py-1.5 text-xs font-medium rounded-lg border border-gray-300 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-800 text-gray-700 dark:text-gray-300"
                    >
                      Test Fire
                    </button>
                    <button
                      onClick={() => handleDeleteWebhook(sub.id)}
                      className="p-1.5 text-gray-400 hover:text-rose-600 rounded-lg hover:bg-rose-50 dark:hover:bg-rose-950/40"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 2: DELIVERY LOGS & RETRIES */}
      {activeTab === 'deliveries' && (
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Webhook Delivery Ledger</h2>
              <p className="text-xs text-gray-500 dark:text-gray-400">
                Complete audit trail of outbound webhook requests with HTTP responses, headers, and manual redelivery triggers.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <select
                value={deliveryFilter}
                onChange={(e) => setDeliveryFilter(e.target.value)}
                className="text-xs rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-900 px-2.5 py-1.5 text-gray-700 dark:text-gray-200"
              >
                <option value="">All Statuses</option>
                <option value="delivered">Delivered (2xx)</option>
                <option value="failed">Failed</option>
                <option value="retrying">Retrying</option>
              </select>
            </div>
          </div>

          {deliveries.length === 0 ? (
            <div className="text-center py-12 border border-gray-200 dark:border-gray-800 rounded-xl">
              <Send className="w-10 h-10 mx-auto text-gray-400 mb-2" />
              <p className="text-sm font-medium text-gray-900 dark:text-gray-200">No outbound delivery events recorded yet</p>
              <p className="text-xs text-gray-500 mt-1">Dispatched webhooks will log their latency, headers, and HTTP status codes here.</p>
            </div>
          ) : (
            <div className="overflow-x-auto border border-gray-200 dark:border-gray-800 rounded-xl">
              <table className="w-full text-left text-xs">
                <thead className="bg-gray-50 dark:bg-gray-900/60 border-b border-gray-200 dark:border-gray-800 text-gray-600 dark:text-gray-300">
                  <tr>
                    <th className="p-3">Event Type</th>
                    <th className="p-3">Target Endpoint</th>
                    <th className="p-3">Status</th>
                    <th className="p-3">HTTP Code</th>
                    <th className="p-3">Attempts</th>
                    <th className="p-3">Dispatched At</th>
                    <th className="p-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200 dark:divide-gray-800 bg-white dark:bg-gray-950">
                  {deliveries
                    .filter((d) => !deliveryFilter || d.status === deliveryFilter)
                    .map((d) => (
                      <tr key={d.id} className="hover:bg-gray-50/50 dark:hover:bg-gray-900/50">
                        <td className="p-3 font-mono font-medium text-gray-900 dark:text-gray-100">
                          {d.event_type}
                        </td>
                        <td className="p-3 font-mono text-gray-500 max-w-xs truncate">
                          {d.target_url || 'Target Subscription'}
                        </td>
                        <td className="p-3">
                          <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold ${
                            d.status === 'delivered'
                              ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                              : d.status === 'failed'
                              ? 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300'
                              : 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                          }`}>
                            {d.status === 'delivered' && <Check className="w-3 h-3" />}
                            {d.status === 'failed' && <AlertTriangle className="w-3 h-3" />}
                            {d.status}
                          </span>
                        </td>
                        <td className="p-3 font-mono">
                          {d.response_status_code ? (
                            <span className={d.response_status_code < 300 ? 'text-emerald-600 font-bold' : 'text-rose-600 font-bold'}>
                              {d.response_status_code}
                            </span>
                          ) : (
                            <span className="text-gray-400">—</span>
                          )}
                        </td>
                        <td className="p-3 text-gray-600 dark:text-gray-400">
                          {d.attempt_count} / 5
                        </td>
                        <td className="p-3 text-gray-500">
                          {new Date(d.created_at).toLocaleTimeString()}
                        </td>
                        <td className="p-3 text-right">
                          <button
                            onClick={() => handleRedeliver(d.id)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium rounded border border-gray-300 dark:border-gray-700 hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-700 dark:text-gray-300"
                            title="Manually retry delivery"
                          >
                            <RotateCcw className="w-3 h-3" />
                            Redeliver
                          </button>
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: DEVELOPER API KEYS */}
      {activeTab === 'api-keys' && (
        <div className="space-y-4">
          <div>
            <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Tenant Scoped API Keys</h2>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              API tokens allow external services to interact securely with the Jaya Dhaba OS platform with granular permissions.
            </p>
          </div>

          {apiKeys.length === 0 ? (
            <div className="text-center py-12 border-2 border-dashed border-gray-200 dark:border-gray-800 rounded-xl">
              <Key className="w-10 h-10 mx-auto text-gray-400 mb-3" />
              <p className="text-sm font-medium text-gray-900 dark:text-gray-200">No API keys generated</p>
              <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                Create a scoped API key to grant external ERPs, reporting tools, or custom scripts access.
              </p>
              <button
                onClick={() => { setShowKeyModal(true); setGeneratedKey(null); }}
                className="mt-4 px-4 py-2 text-sm font-medium bg-indigo-600 text-white rounded-lg hover:bg-indigo-700"
              >
                Generate API Key
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4">
              {apiKeys.map((k) => (
                <div
                  key={k.id}
                  className="p-4 rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900/60 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4"
                >
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm text-gray-900 dark:text-gray-100">{k.name}</span>
                      <span className="font-mono text-xs px-2 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400">
                        {k.key_prefix}...
                      </span>
                      <span className={`px-2 py-0.5 rounded text-xs font-semibold ${
                        k.is_active
                          ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                          : 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300'
                      }`}>
                        {k.is_active ? 'Active' : 'Revoked'}
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-xs text-gray-500 mr-1">Scopes:</span>
                      {(k.scopes || []).map((sc) => (
                        <span
                          key={sc}
                          className="px-2 py-0.5 rounded text-xs font-mono bg-indigo-50 dark:bg-indigo-950/40 text-indigo-700 dark:text-indigo-300 border border-indigo-100 dark:border-indigo-900/50"
                        >
                          {sc}
                        </span>
                      ))}
                    </div>

                    <p className="text-xs text-gray-400">
                      Created: {new Date(k.created_at).toLocaleDateString()} • Last used: {k.last_used_at ? new Date(k.last_used_at).toLocaleString() : 'Never'}
                    </p>
                  </div>

                  {k.is_active && (
                    <button
                      onClick={() => handleRevokeApiKey(k.id)}
                      className="px-3 py-1.5 text-xs font-semibold rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 border border-rose-200 dark:border-rose-900 transition-colors"
                    >
                      Revoke Key
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 4: AGGREGATOR ADAPTERS & OMNICHANNEL */}
      {activeTab === 'aggregators' && (
        <div className="space-y-4">
          <div>
            <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Omnichannel Channel Contracts</h2>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              Contract integrity status, webhook ingestion endpoints, and security policies for food delivery platforms.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {[
              {
                id: 'ZOMATO',
                name: 'Zomato Sandbox / Live',
                endpoint: '/api/v1/omnichannel/webhook/ZOMATO',
                security: 'HMAC-SHA256 (300s window)',
                antiSpoof: 'Server-authoritative prices',
                status: 'Operational',
              },
              {
                id: 'SWIGGY',
                name: 'Swiggy Sandbox / Live',
                endpoint: '/api/v1/omnichannel/webhook/SWIGGY',
                security: 'HMAC-SHA256 (300s window)',
                antiSpoof: 'Server-authoritative prices',
                status: 'Operational',
              },
              {
                id: 'DOTPE',
                name: 'DotPe Direct Order Ingress',
                endpoint: '/api/v1/omnichannel/webhook/DOTPE',
                security: 'Token Verification',
                antiSpoof: 'Catalog Verified',
                status: 'Configured',
              },
              {
                id: 'WHATSAPP',
                name: 'WhatsApp Business Cloud API',
                endpoint: '/api/v1/omnichannel/webhook/WHATSAPP',
                security: 'Meta Webhook Verification',
                antiSpoof: 'POS Live Catalog',
                status: 'Connected',
              },
              {
                id: 'DIRECT_WEB',
                name: 'Direct Storefront Webhook',
                endpoint: '/api/v1/omnichannel/webhook/DIRECT_WEB',
                security: 'Internal Session Auth',
                antiSpoof: 'Exact DB Price Lock',
                status: 'Active',
              },
            ].map((agg) => (
              <div
                key={agg.id}
                className="p-4 rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900/60 shadow-sm space-y-3"
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold text-sm text-gray-900 dark:text-white">{agg.name}</span>
                  <span className="px-2 py-0.5 rounded text-xs font-semibold bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 flex items-center gap-1">
                    <CheckCircle2 className="w-3 h-3" />
                    {agg.status}
                  </span>
                </div>

                <div className="text-xs space-y-1.5 text-gray-600 dark:text-gray-400">
                  <div>
                    <span className="font-semibold text-gray-700 dark:text-gray-300">Ingress Endpoint:</span>
                    <p className="font-mono text-[11px] text-indigo-600 dark:text-indigo-400 break-all">{agg.endpoint}</p>
                  </div>
                  <div>
                    <span className="font-semibold text-gray-700 dark:text-gray-300">Replay Defense:</span>
                    <p>{agg.security}</p>
                  </div>
                  <div>
                    <span className="font-semibold text-gray-700 dark:text-gray-300">Price Protection:</span>
                    <p className="text-emerald-600 dark:text-emerald-400 font-medium">{agg.antiSpoof}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* MODAL: GENERATE API KEY */}
      {showKeyModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
          <div className="bg-white dark:bg-gray-900 rounded-xl max-w-md w-full p-6 space-y-4 shadow-xl border border-gray-200 dark:border-gray-800">
            <h3 className="text-lg font-bold text-gray-900 dark:text-white">
              {generatedKey ? 'API Key Generated' : 'Create Scoped API Key'}
            </h3>

            {generatedKey ? (
              <div className="space-y-4">
                <div className="p-3 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-900 rounded-lg text-xs text-amber-800 dark:text-amber-300 flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>
                    Copy this key now! For security reasons, the full key is never stored in plaintext and cannot be displayed again.
                  </span>
                </div>

                <div className="relative">
                  <input
                    type="text"
                    readOnly
                    value={generatedKey}
                    className="w-full font-mono text-xs p-3 pr-20 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-300 dark:border-gray-700 select-all"
                  />
                  <button
                    onClick={() => copyToClipboard(generatedKey)}
                    className="absolute right-2 top-2 px-3 py-1 bg-indigo-600 hover:bg-indigo-700 text-white rounded text-xs flex items-center gap-1"
                  >
                    {copiedKey ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                    {copiedKey ? 'Copied' : 'Copy'}
                  </button>
                </div>

                <button
                  onClick={() => setShowKeyModal(false)}
                  className="w-full py-2 bg-gray-900 dark:bg-gray-100 dark:text-gray-900 text-white font-medium text-sm rounded-lg"
                >
                  Done
                </button>
              </div>
            ) : (
              <form onSubmit={handleCreateApiKey} className="space-y-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-700 dark:text-gray-300 mb-1">
                    Key Name / Integration Label
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Tally ERP Sync, Nightly Accounting"
                    value={keyName}
                    onChange={(e) => setKeyName(e.target.value)}
                    className="w-full text-sm p-2.5 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-gray-900 dark:text-white"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-gray-700 dark:text-gray-300 mb-2">
                    Permissions & Scopes
                  </label>
                  <div className="space-y-2">
                    {availableScopes.map((scope) => (
                      <label key={scope.id} className="flex items-center gap-2 text-xs text-gray-700 dark:text-gray-300 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={keyScopes.includes(scope.id)}
                          onChange={(e) => {
                            if (e.target.checked) {
                              setKeyScopes([...keyScopes, scope.id]);
                            } else {
                              setKeyScopes(keyScopes.filter((s) => s !== scope.id));
                            }
                          }}
                          className="rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
                        />
                        <span className="font-mono">{scope.id}</span>
                        <span className="text-gray-400 text-[11px]">({scope.label})</span>
                      </label>
                    ))}
                  </div>
                </div>

                <div className="flex items-center justify-end gap-2 pt-3 border-t border-gray-200 dark:border-gray-800">
                  <button
                    type="button"
                    onClick={() => setShowKeyModal(false)}
                    className="px-4 py-2 text-sm text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-4 py-2 text-sm font-semibold text-white bg-indigo-600 hover:bg-indigo-700 rounded-lg"
                  >
                    Generate Token
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

      {/* MODAL: REGISTER WEBHOOK */}
      {showWebhookModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
          <div className="bg-white dark:bg-gray-900 rounded-xl max-w-md w-full p-6 space-y-4 shadow-xl border border-gray-200 dark:border-gray-800">
            <h3 className="text-lg font-bold text-gray-900 dark:text-white">Register Webhook Endpoint</h3>

            <form onSubmit={handleCreateWebhook} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-gray-700 dark:text-gray-300 mb-1">
                  Target HTTPS URL
                </label>
                <input
                  type="url"
                  required
                  placeholder="https://api.partner.com/webhook/jaya"
                  value={targetUrl}
                  onChange={(e) => setTargetUrl(e.target.value)}
                  className="w-full text-sm p-2.5 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-gray-900 dark:text-white font-mono"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-700 dark:text-gray-300 mb-1">
                  Custom Signing Secret (Optional)
                </label>
                <input
                  type="text"
                  placeholder="Auto-generated if left empty"
                  value={customSecret}
                  onChange={(e) => setCustomSecret(e.target.value)}
                  className="w-full text-sm p-2.5 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-gray-900 dark:text-white font-mono"
                />
                <p className="text-[11px] text-gray-400 mt-1">Used to compute X-Jaya-Signature HMAC-SHA256.</p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-700 dark:text-gray-300 mb-2">
                  Event Subscriptions
                </label>
                <div className="space-y-2">
                  {availableEvents.map((ev) => (
                    <label key={ev.id} className="flex items-center gap-2 text-xs text-gray-700 dark:text-gray-300 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={selectedEvents.includes(ev.id)}
                        onChange={(e) => {
                          if (e.target.checked) {
                            setSelectedEvents([...selectedEvents, ev.id]);
                          } else {
                            setSelectedEvents(selectedEvents.filter((s) => s !== ev.id));
                          }
                        }}
                        className="rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
                      />
                      <span className="font-mono">{ev.label}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="flex items-center justify-end gap-2 pt-3 border-t border-gray-200 dark:border-gray-800">
                <button
                  type="button"
                  onClick={() => setShowWebhookModal(false)}
                  className="px-4 py-2 text-sm text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 text-sm font-semibold text-white bg-indigo-600 hover:bg-indigo-700 rounded-lg"
                >
                  Register Webhook
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
