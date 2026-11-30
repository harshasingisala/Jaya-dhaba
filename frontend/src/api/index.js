
import { API_BASE_URL, USE_DEV_CUSTOMER_FALLBACKS } from './config.js';
import { pickFields } from '../utils/sanitize.js';
import { fetchWithRetry } from '../utils/retry.js';
import { clearAuthSession, getAccessToken, setAuthSession } from '../utils/authSession.js';
import { PAPER_MENU_PORTIONS, normalizePaperMenuName } from '../data/paperMenuPortions.js';

const BASE_URL = API_BASE_URL;
const SESSION_KEY = 'user';
let redirectingToLogin = false;
const pendingRequests = new Map();

const DEV_MENU_ITEMS = [
  {
    id: 'dev-biryani',
    name: 'Heritage Chicken Biryani',
    category: 'Biryani',
    description: 'Aromatic long-grain rice layered with slow-cooked chicken and house spices.',
    price_half: 180,
    price_full: 320,
    price: 320,
    img: '/chicken.png',
    available: true,
    dietary_tags: ['Halal'],
    spice_level: 3,
  },
  {
    id: 'dev-paneer',
    name: 'Paneer Butter Masala',
    category: 'Curries',
    description: 'Soft paneer simmered in a rich tomato and cashew gravy.',
    price_half: 160,
    price_full: 280,
    price: 280,
    img: '/paneer.png',
    available: true,
    dietary_tags: ['Veg'],
    spice_level: 2,
  },
  {
    id: 'dev-naan',
    name: 'Garlic Butter Naan',
    category: 'Breads',
    description: 'Tandoor-baked naan brushed with garlic butter.',
    price_full: 70,
    price: 70,
    img: '/naan.png',
    available: true,
    dietary_tags: ['Veg'],
    spice_level: 1,
  },
  {
    id: 'dev-lassi',
    name: 'Royal Sweet Lassi',
    category: 'Beverages',
    description: 'Chilled yogurt drink with a smooth, classic finish.',
    price_full: 90,
    price: 90,
    img: '/lassi.png',
    available: true,
    dietary_tags: ['Veg'],
    spice_level: 1,
  },
];

const dedupedFetch = async (url, options = {}) => {
  const method = (options.method || 'GET').toUpperCase();
  if (method !== 'GET') return fetchWithRetry(url, options);

  const key = `${method}:${url}`;
  if (pendingRequests.has(key)) {
    return (await pendingRequests.get(key)).clone();
  }

  const promise = fetchWithRetry(url, options).finally(() => pendingRequests.delete(key));
  pendingRequests.set(key, promise);
  return (await promise).clone();
};

const API_TO_UI_STATUS = {
  pending: 'Placed',
  confirmed: 'Confirmed',
  preparing: 'Preparing',
  ready: 'Ready',
  served: 'Enjoying',
  cancelled: 'Cancelled',
};

const UI_TO_API_STATUS = {
  Placed: 'pending',
  Confirmed: 'confirmed',
  Preparing: 'preparing',
  Ready: 'ready',
  Served: 'served',
  Enjoying: 'served',
  Cancelled: 'cancelled',
};

function getCsrfToken() {
  const cookies = document.cookie.split(';');
  for (const cookie of cookies) {
    const [name, value] = cookie.trim().split('=');
    if (name === 'csrf_token') return decodeURIComponent(value);
  }
  return null;
}

function getAuthToken() {
  return getAccessToken();
}

const getToken = getAuthToken;

class ApiRequestError extends Error {
  constructor(message, { status, payload, url } = {}) {
    super(message);
    this.name = 'ApiRequestError';
    this.status = status;
    this.payload = payload;
    this.url = url;
  }
}

function logDevWarning(message, err) {
  if (import.meta.env.DEV) {
    console.warn(message, err);
  }
}

function handleExpiredSession() {
  if (redirectingToLogin) return;
  if (window.location.pathname.startsWith('/admin/login')) return;

  redirectingToLogin = true;
  clearAuthSession();
  window.location.href = '/admin/login';
}

export function isTokenExpired(token) {
  try {
    const payload = JSON.parse(atob(token.split('.')[1]));
    return (payload.exp - 10) * 1000 < Date.now();
  } catch (err) {
    logDevWarning('Unable to read admin session token.', err);
    return false;
  }
}

async function ensureCsrfToken(forceRefresh = false) {
  const existing = getCsrfToken();
  if (existing && !forceRefresh) return existing;
  const res = await dedupedFetch(`${BASE_URL}/api/csrf-token`, {
    method: 'GET',
    credentials: 'include',
  });
  if (!res.ok) throw new Error('Unable to prepare secure request.');
  const data = await res.json();
  return data?.data?.csrfToken || data?.csrfToken || getCsrfToken();
}

export async function refreshSession() {
  const csrfToken = await ensureCsrfToken(true);
  const res = await fetchWithRetry(`${BASE_URL}/api/auth/refresh`, {
    method: 'POST',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(csrfToken && { 'X-CSRF-Token': csrfToken }),
    },
  });
  const payload = await res.json().catch(() => ({}));
  if (!res.ok) {
    clearAuthSession();
    return null;
  }
  const data = payload?.data || payload;
  if (!data?.user || !data?.access_token) return null;
  return {
    user: setAuthSession(data.user, data.access_token),
    accessToken: data.access_token,
  };
}

export async function request(path, options = {}) {
  const { rawResponse = false, ...fetchOptions } = options;
  const method = (fetchOptions.method || 'GET').toUpperCase();
  const headers = {
    'Content-Type': 'application/json',
    ...(fetchOptions.headers || {}),
  };
  
  const ctx = window.__JAYA_ACTIVE_CONTEXT__;
  let currentEpoch = undefined;
  
  if (ctx) {
    if (ctx['X-Tenant-Id']) headers['X-Tenant-Id'] = ctx['X-Tenant-Id'];
    if (ctx['X-Group-Id']) headers['X-Group-Id'] = ctx['X-Group-Id'];
    if (ctx['X-Brand-Id']) headers['X-Brand-Id'] = ctx['X-Brand-Id'];
    if (ctx['X-Outlet-Id']) headers['X-Outlet-Id'] = ctx['X-Outlet-Id'];
    currentEpoch = ctx.epoch;
  }

  // Inject staff attribution token (set by StaffContext via PIN auth)
  const staffToken = window.__JAYA_STAFF_TOKEN__;
  if (staffToken && !headers['X-Staff-Token']) {
    headers['X-Staff-Token'] = staffToken;
  }

  const token = getAuthToken();
  if (token && isTokenExpired(token)) {
    handleExpiredSession();
    throw new Error('Session expired');
  }
  if (token && !headers.Authorization) headers.Authorization = `Bearer ${token}`;
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method) && !headers['X-CSRF-Token']) {
    headers['X-CSRF-Token'] = await ensureCsrfToken();
  }

  const url = `${BASE_URL}${path}`;
  const makeFetch = async () => {
    const response = await dedupedFetch(url, {
      ...fetchOptions,
      method,
      credentials: 'include',
      headers,
    });
    return response;
  };
  let res = await makeFetch();
  
  if (currentEpoch !== undefined && window.__JAYA_ACTIVE_CONTEXT__ && currentEpoch !== window.__JAYA_ACTIVE_CONTEXT__.epoch) {
    const err = new Error('Stale request aborted due to context switch');
    err.name = 'AbortError';
    throw err;
  }
  
  const payload = await res.json().catch((err) => {
    logDevWarning('Unable to parse API response JSON.', err);
    return {};
  });
  if (
    res.status === 403 &&
    method !== 'GET' &&
    String(payload.message || '').toLowerCase().includes('csrf')
  ) {
    headers['X-CSRF-Token'] = await ensureCsrfToken(true);
    res = await makeFetch();
    const retryPayload = await res.json().catch((err) => {
      logDevWarning('Unable to parse retried API response JSON.', err);
      return {};
    });
    if (!res.ok) {
      throw new ApiRequestError(
        retryPayload.msg || retryPayload.message || retryPayload.error || `Request failed (${res.status})`,
        { status: res.status, payload: retryPayload, url },
      );
    }
    if (rawResponse) return retryPayload;
    return retryPayload?.data ?? retryPayload;
  }
  if (res.status === 401 || res.status === 422) {
    handleExpiredSession();
  }
  if (!res.ok) {
    throw new ApiRequestError(
      payload.msg || payload.message || payload.error || `Request failed (${res.status})`,
      { status: res.status, payload, url },
    );
  }
  if (rawResponse) return payload;
  return payload?.data ?? payload;
}

async function blobRequest(path, options = {}) {
  const method = (options.method || 'GET').toUpperCase();
  const headers = {
    ...(options.headers || {}),
  };
  const token = getAuthToken();
  if (token && !headers.Authorization) headers.Authorization = `Bearer ${token}`;
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method) && !headers['X-CSRF-Token']) {
    headers['X-CSRF-Token'] = await ensureCsrfToken();
  }
  const res = await fetchWithRetry(`${BASE_URL}${path}`, {
    ...options,
    method,
    credentials: 'include',
    headers,
  });
  if (!res.ok) {
    const payload = await res.json().catch(() => ({}));
    throw new ApiRequestError(payload.message || payload.error || `Request failed (${res.status})`, {
      status: res.status,
      payload,
      url: `${BASE_URL}${path}`,
    });
  }
  return res.blob();
}

function normalizeMenuItem(item) {
  const price = item.price ?? item.price_full ?? item.price_half ?? 0;
  const isAvailable = item.is_available ?? item.available ?? true;
  const paperPortions = PAPER_MENU_PORTIONS[normalizePaperMenuName(item.name)] || {};

  return {
    ...item,
    price,
    price_single: item.price_single ?? paperPortions.single,
    price_full: item.price_full ?? paperPortions.full ?? price,
    price_family: item.price_family ?? paperPortions.family,
    price_jumbo: item.price_jumbo ?? paperPortions.jumbo,
    available: isAvailable,
    is_available: isAvailable,
    img: item.img || item.image_url || item.image || '/biryani.png',
    desc: item.desc || item.description || '',
  };
}

async function resolveCategoryId(categoryValue) {
  const categoryText = String(categoryValue || '').trim();
  if (!categoryText) return '';
  const menuPayload = await request('/api/menu');
  const categories = Array.isArray(menuPayload?.categories) ? menuPayload.categories : [];
  const match = categories.find((category) =>
    String(category.id) === categoryText ||
    String(category.name || '').toLowerCase() === categoryText.toLowerCase()
  );
  if (!match?.id) {
    throw new Error(`Category "${categoryText}" was not found. Use an existing menu category.`);
  }
  return match.id;
}

function normalizeOrder(order) {
  if (!order) return order;
  const rawStatus = String(order.status || 'pending');
  const status = API_TO_UI_STATUS[rawStatus.toLowerCase()] || rawStatus;
  const total = Number(order.total || order.total_amount || 0);
  const subtotal = Number(order.subtotal || 0);
  const tax = Number(order.tax || 0);
  return {
    ...order,
    status,
    customer_name: order.customer_name || order.guest_name || 'Guest',
    customer: order.customer || order.guest_name || 'Guest',
    table: order.table_label || order.table || order.table_number || order.table_id || 'Guest',
    table_label: order.table_label || order.table || order.table_number || '',
    time: order.time || (order.created_at ? new Date(order.created_at).toLocaleString('en-IN') : ''),
    total,
    subtotal,
    tax,
    items: Array.isArray(order.items) ? order.items.map((item) => ({
      ...item,
      price: Number(item.price ?? item.unit_price ?? 0),
    })) : [],
  };
}

function sanitizeOrderItem(item) {
  const rawId = item.menu_item_id ?? item.id;
  const qty = Math.max(1, parseInt(item.qty ?? item.quantity ?? 1, 10) || 1);
  const existingNote = [item.instructions, item.special_note].filter(Boolean).join(' | ');
  const portionNote = item.portionLabel && !existingNote.includes(`Portion: ${item.portionLabel}`) ? `Portion: ${item.portionLabel}` : '';
  const note = [portionNote, existingNote].filter(Boolean).join(' | ');
  const cleanItem = {
    menu_item_id: String(rawId || ''),
    qty,
    special_note: String(note),
  };

  return cleanItem;
}

function normalizeCustomerName(value) {
  return String(value ?? 'Guest').trim().slice(0, 100) || 'Guest';
}

function normalizeReservation(reservation) {
  if (!reservation) return reservation;
  const rawStatus = String(reservation.status || 'confirmed').toLowerCase();
  const statusMap = {
    confirmed: 'Confirmed',
    completed: 'Completed',
    cancelled: 'Cancelled',
  };
  const reservedAt = reservation.reserved_at || reservation.time || '';
  return {
    ...reservation,
    name: reservation.name || reservation.guest_name || 'Guest',
    tableNo: reservation.tableNo || reservation.table_id || 'TBD',
    time: reservedAt ? new Date(reservedAt).toLocaleString('en-IN') : '',
    guests: reservation.guests || reservation.party_size,
    partySize: reservation.partySize || reservation.party_size,
    status: statusMap[rawStatus] || 'New',
  };
}

function normalizeReservationPayload(payload = {}) {
  const date = String(payload.date || '').trim();
  const time = String(payload.time || '19:00').trim();
  const reservedAt = payload.reserved_at || (date ? `${date}T${time || '19:00'}:00+05:30` : '');
  const partySize = parseInt(payload.party_size ?? payload.guests ?? payload.partySize ?? 1, 10);

  return {
    table_id: payload.table_id || null,
    party_size: Number.isFinite(partySize) ? partySize : 1,
    reserved_at: reservedAt,
    duration_minutes: parseInt(payload.duration_minutes ?? 90, 10) || 90,
    guest_name: String(payload.guest_name ?? payload.name ?? '').trim(),
    guest_phone: String(payload.guest_phone ?? payload.phone ?? '').trim(),
    notes: String(payload.notes ?? payload.note ?? '').trim(),
  };
}

const api = {
  request,
  refreshSession,

  get: async (path, options = {}) => {
    const res = await request(path, { ...options, method: 'GET' });
    return typeof res === 'object' && res !== null ? { data: res, ...res } : { data: res };
  },

  post: async (path, body, options = {}) => {
    const res = await request(path, {
      ...options,
      method: 'POST',
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    return typeof res === 'object' && res !== null ? { data: res, ...res } : { data: res };
  },

  patch: async (path, body, options = {}) => {
    const res = await request(path, {
      ...options,
      method: 'PATCH',
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    return typeof res === 'object' && res !== null ? { data: res, ...res } : { data: res };
  },

  delete: async (path, options = {}) => {
    const res = await request(path, { ...options, method: 'DELETE' });
    return typeof res === 'object' && res !== null ? { data: res, ...res } : { data: res };
  },

  getMenu: async (tableParam = '') => {
    if (USE_DEV_CUSTOMER_FALLBACKS && !tableParam) return DEV_MENU_ITEMS.map(normalizeMenuItem);
    const query = tableParam ? `?table=${encodeURIComponent(tableParam)}` : '';
    const data = await request(`/api/menu${query}`);
    if (tableParam) {
      return {
        ...data,
        table: data.table || null,
        categories: Array.isArray(data.categories) ? data.categories : [],
        items: Array.isArray(data.items) ? data.items.map(normalizeMenuItem) : [],
      };
    }
    if (data.items && Array.isArray(data.items)) return data.items.map(normalizeMenuItem);
    return [];
  },

  verifyQrToken: async (token) => {
    const data = await request('/api/qr/verify', {
      method: 'POST',
      body: JSON.stringify({ token }),
    });
    return data?.data || data;
  },

  getTableSessionMenu: async (tableSession) => {
    const data = await request(`/api/menu?table_session=${encodeURIComponent(tableSession)}`);
    return {
      ...data,
      table: data.table || null,
      categories: Array.isArray(data.categories) ? data.categories : [],
      items: Array.isArray(data.items) ? data.items.map(normalizeMenuItem) : [],
    };
  },

  getGroupCart: async (tableSession) => {
    const data = await request(`/api/session/cart?table_session=${encodeURIComponent(tableSession)}`);
    return Array.isArray(data?.cart) ? data.cart : [];
  },

  addGroupCartItem: async ({ tableSession, itemId, quantity = 1, addedBy = 'Guest' }) => {
    const data = await request('/api/session/cart/add', {
      method: 'POST',
      body: JSON.stringify({
        table_session: tableSession,
        item_id: itemId,
        quantity,
        added_by: addedBy,
      }),
    });
    return Array.isArray(data?.cart) ? data.cart : [];
  },

  removeGroupCartItem: async ({ tableSession, itemId, addedBy = 'Guest' }) => {
    const data = await request('/api/session/cart/remove', {
      method: 'POST',
      body: JSON.stringify({
        table_session: tableSession,
        item_id: itemId,
        added_by: addedBy,
      }),
    });
    return Array.isArray(data?.cart) ? data.cart : [];
  },

  resolveTable: async (tableNumber) => {
    const data = await request(`/api/tables/resolve?table=${encodeURIComponent(tableNumber)}`);
    return data.table || data;
  },

  placeOrder: async (payload) => {
    return api.createOrder(payload);
  },

  getAdminMenu: async () => {
    const data = await request('/api/admin/menu');
    if (data.items && Array.isArray(data.items)) return data.items.map(normalizeMenuItem);
    return [];
  },

  addMenuItem: async (...args) => {
    const item = args.length > 1 ? args[1] : args[0];
    const categoryId = item.category_id || await resolveCategoryId(item.category);
    const payload = {
      category_id: categoryId,
      name: item.name,
      price: parseInt(item.price_full ?? item.price ?? 0, 10),
      description: item.description || '',
      available: item.is_available ?? item.available ?? true,
    };
    const data = await request('/api/admin/menu', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    const created = data?.item || data;
    if (created?.id) {
      const menu = await api.getAdminMenu();
      return normalizeMenuItem(menu.find((menuItem) => String(menuItem.id) === String(created.id)) || created);
    }
    return normalizeMenuItem(created);
  },

  updateMenuItem: async (itemId, updates) => {
    const payload = pickFields(updates, [
      'category',
      'category_id',
      'name',
      'description',
      'price',
      'price_full',
      'image_url',
      'dietary_tags',
      'available',
      'is_available',
      'chef_note',
      'ingredients',
      'spice_level',
      'calories',
      'protein_g',
      'carbs_g',
      'fat_g',
      'model_url',
    ]);
    if (payload.category && payload.category_id === undefined) {
      payload.category_id = await resolveCategoryId(payload.category);
      delete payload.category;
    }
    if (payload.price_full !== undefined && payload.price === undefined) {
      payload.price = parseInt(payload.price_full, 10);
      delete payload.price_full;
    }
    if (payload.is_available !== undefined && payload.available === undefined) {
      payload.available = payload.is_available;
      delete payload.is_available;
    }
    const data = await request(`/api/admin/menu/${itemId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
    const updated = data?.item || data;
    if (!updated?.id) {
      const menu = await api.getAdminMenu();
      return normalizeMenuItem(menu.find((item) => String(item.id) === String(itemId)) || { id: itemId, ...updates });
    }
    return normalizeMenuItem(updated);
  },

  deleteMenuItem: async (itemId) => {
    await request(`/api/admin/menu/${itemId}`, { method: 'DELETE' });
    return true;
  },

  toggleMenuAvailability: async (itemId, available) => {
    const data = await request(`/api/admin/menu/${itemId}/availability`, {
      method: 'PATCH',
      body: JSON.stringify({ available: !!available }),
    });
    if (data?.item) return normalizeMenuItem(data.item);
    return { id: itemId, available: !!available, is_available: !!available };
  },

  getOrders: async () => {
    const data = await request('/api/admin/orders');
    return (Array.isArray(data) ? data : []).map(normalizeOrder);
  },

  getAdminOrders: async () => {
    return api.getOrders();
  },

  getKitchenOrders: async () => {
    const data = await request('/api/kitchen/orders');
    const rows = Array.isArray(data) ? data : data.data || [];
    return rows.map(normalizeOrder);
  },

  getOrderStats: async () => {
    return request('/api/admin/orders/stats');
  },

  getAdminTables: async () => {
    const data = await request('/api/admin/tables');
    return Array.isArray(data) ? data : data.tables || [];
  },

  bulkCreateTables: async (count, capacity = 4) => {
    const data = await request('/api/admin/tables/bulk', {
      method: 'POST',
      body: JSON.stringify({ count: Number(count), capacity: Number(capacity) }),
    });
    return Array.isArray(data) ? data : data.tables || [];
  },

  getTableQRCode: async (tableId) => {
    return blobRequest(`/api/admin/tables/${tableId}/qr-code`, { method: 'GET' });
  },

  downloadAllQRs: async () => {
    return blobRequest('/api/admin/tables/qr-codes', { method: 'POST' });
  },

  clearTable: async (tableId) => {
    return request(`/api/admin/tables/${tableId}/clear`, { method: 'PATCH' });
  },

  rotateTableQr: async (tableId) => {
    const data = await request(`/api/admin/tables/${tableId}/rotate-qr`, { method: 'POST' });
    return data.table || data;
  },

  callWaiter: async ({ tableSession, reason }) => {
    return request('/api/waiter/call', {
      method: 'POST',
      body: JSON.stringify({ table_session: tableSession, reason }),
    });
  },

  getWaiterCalls: async () => {
    const data = await request('/api/waiter/calls');
    return Array.isArray(data) ? data : data.calls || [];
  },

  getWaiterCallHistory: async () => {
    const data = await request('/api/waiter/calls?include_resolved=true');
    return Array.isArray(data) ? data : data.calls || [];
  },

  resolveWaiterCall: async (callId) => {
    return request(`/api/waiter/calls/${encodeURIComponent(callId)}/resolve`, { method: 'PATCH' });
  },

  updateTable: async (tableId, updates) => {
    const data = await request(`/api/admin/tables/${tableId}`, {
      method: 'PATCH',
      body: JSON.stringify(updates),
    });
    return data.table || data;
  },

  getOrderArchive: async (date = '') => {
    const query = date ? `?date=${encodeURIComponent(date)}` : '';
    const data = await request(`/api/admin/orders/archive${query}`);
    return (Array.isArray(data) ? data : []).map(normalizeOrder);
  },

  getOrder: async (id, token = '') => {
    if (!id) throw new Error('Order ID is required');
    const isNumeric = /^\d+$/.test(String(id).trim());
    const suffix = token ? `?token=${encodeURIComponent(token)}` : '';
    const data = await request(isNumeric ? `/api/orders/by-number/${id}${suffix}` : `/api/orders/${id}${suffix}`);
    return normalizeOrder(data);
  },

  createOrder: async (orderPayload) => {
    // Cash/manual orders still use the existing DB-first order path; Razorpay orders use createPaymentOrder + verifyPayment.
    const cleanItems = (orderPayload.items || []).map(sanitizeOrderItem);
    const payload = {
      guest_name: normalizeCustomerName(orderPayload.customer_name ?? orderPayload.guest_name ?? orderPayload.name),
      guest_phone: String(orderPayload.guest_phone ?? orderPayload.phone ?? '').trim(),
      order_type: orderPayload.order_type ?? (orderPayload.table_number === 'Parcel' ? 'pickup' : 'dine_in'),
      source: orderPayload.source || 'customer',
      payment_method: orderPayload.payment_method || '',
      items: cleanItems,
    };
    if (orderPayload.table_id) payload.table_id = orderPayload.table_id;
    if (orderPayload.table_token) payload.table_token = orderPayload.table_token;
    if (orderPayload.table_session) payload.table_session = orderPayload.table_session;
    if (orderPayload.group_cart) payload.group_cart = true;
    const idempotencyKey = orderPayload.idempotency_key || crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`;
    const data = await request('/api/orders', {
      method: 'POST',
      headers: { 'Idempotency-Key': idempotencyKey },
      body: JSON.stringify({ ...payload, idempotency_key: idempotencyKey }),
    });
    return normalizeOrder(data);
  },

  createPaymentOrder: async (orderPayload) => {
    const idempotencyKey = orderPayload.idempotency_key || crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`;
    const cleanItems = (orderPayload.items || []).map(sanitizeOrderItem);
    const intentPayload = {
      guest_name: normalizeCustomerName(orderPayload.customer_name ?? orderPayload.guest_name ?? orderPayload.name),
      guest_phone: String(orderPayload.guest_phone ?? orderPayload.phone ?? '').trim(),
      order_type: orderPayload.order_type ?? (orderPayload.table_number === 'Parcel' ? 'pickup' : 'dine_in'),
      source: orderPayload.source || 'customer',
      payment_method: 'razorpay',
      items: cleanItems,
      idempotency_key: idempotencyKey,
    };
    if (orderPayload.table_id) intentPayload.table_id = orderPayload.table_id;
    if (orderPayload.table_token) intentPayload.table_token = orderPayload.table_token;
    if (orderPayload.table_session) intentPayload.table_session = orderPayload.table_session;
    if (orderPayload.group_cart) intentPayload.group_cart = true;
    const intent = await request('/api/orders', {
      method: 'POST',
      headers: { 'Idempotency-Key': intentPayload.idempotency_key },
      body: JSON.stringify(intentPayload),
    });
    return request('/api/payments/create-order', {
      method: 'POST',
      body: JSON.stringify({
        pending_intent: intent.pending_intent,
        customer_name: intentPayload.guest_name,
      }),
    });
  },

  verifyPayment: async (payload) => {
    return request('/api/payments/verify', {
      method: 'POST',
      rawResponse: true,
      body: JSON.stringify(payload),
    });
  },

  updateOrderStatus: async (orderId, status) => {
    const data = await request(`/api/admin/orders/${orderId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status: UI_TO_API_STATUS[status] || status }),
    });
    return normalizeOrder(data);
  },

  updateKitchenItemStatus: async (orderId, itemId, status) => {
    return request(`/api/kitchen/orders/${orderId}/items/${itemId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    });
  },

  bulkUpdateKitchenItemStatus: async (orderId, itemIds, status) => {
    return request(`/api/kitchen/orders/${orderId}/items/bulk-status`, {
      method: 'POST',
      body: JSON.stringify({ item_ids: itemIds, status }),
    });
  },

  createSplit: async (orderId, tableSession, mode, splits) => {
    return request(`/api/orders/${orderId}/split`, {
      method: 'POST',
      body: JSON.stringify({ table_session: tableSession, mode, splits }),
    });
  },

  getSplitStatus: async (orderId, tableSession) => {
    return request(`/api/orders/${orderId}/split?table_session=${encodeURIComponent(tableSession)}`);
  },

  bulkUpdateOrderStatus: async (orderIds, status) => {
    if (!Array.isArray(orderIds) || orderIds.length === 0) {
      return [];
    }
    return request('/api/admin/orders/bulk-status', {
      method: 'PATCH',
      body: JSON.stringify({
        order_ids: orderIds,
        status: UI_TO_API_STATUS[status] || status,
      }),
    });
  },

  bulkArchiveOrders: async (orderIds) => {
    return request('/api/admin/orders/bulk-archive', {
      method: 'PATCH',
      body: JSON.stringify({ order_ids: orderIds }),
    });
  },

  clearServedOrders: async () => {
    return request('/api/admin/orders/clear-served', { method: 'PATCH' });
  },

  archiveAllOrders: async () => {
    return request('/api/admin/orders/archive-all', { method: 'PATCH' });
  },

  submitOrderFeedback: async ({ orderNumber, rating, comment = '' }) => {
    return request('/api/feedback', {
      method: 'POST',
      body: JSON.stringify({
        order_id: Number(orderNumber),
        rating: Number(rating),
        comment,
      }),
    });
  },

  getAdminStats: async () => {
    const stats = await request('/api/admin/stats');
    return {
      ...stats,
      revenue: Number(stats.revenue || 0),
      orders: Number(stats.orders || stats.total_orders || 0),
    };
  },

  getStats: async () => {
    return api.getAdminStats();
  },

  getRevenue: async (opts = {}) => {
    const params = new URLSearchParams();
    if (opts.from_date) params.append('from_date', opts.from_date);
    if (opts.to_date) params.append('to_date', opts.to_date);
    const query = params.toString();
    return request(`/api/admin/revenue${query ? `?${query}` : ''}`);
  },

  exportAnalytics: async () => {
    return request('/api/admin/analytics/export');
  },

  getDailyReport: async (date) => {
    const query = date ? `?date=${encodeURIComponent(date)}` : '';
    return request(`/api/admin/daily-report${query}`);
  },

  flushStats: async () => {
    return request('/api/admin/flush', { method: 'POST' });
  },

  getEnterpriseCommandCenter: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/v1/enterprise/command-center${qs ? `?${qs}` : ''}`);
  },

  getEnterpriseGroupPnl: async (arg) => {
    let qs = '';
    if (typeof arg === 'string') {
      qs = `month=${encodeURIComponent(arg)}`;
    } else if (typeof arg === 'object' && arg !== null) {
      qs = new URLSearchParams(arg).toString();
    }
    return request(`/api/v1/enterprise/group-pnl${qs ? `?${qs}` : ''}`);
  },

  getSettings: async () => {
    return request('/api/admin/settings');
  },

  updateSettings: async (...args) => {
    const updates = args.length > 1 ? args[1] : args[0];
    const payload = pickFields(updates, [
      'name',
      'tagline',
      'hours',
      'contact',
      'status',
      'address',
      'taxRate',
      'currency',
      'upi_id',
      'upi',
    ]);
    return request('/api/admin/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  getContact: async () => {
    if (USE_DEV_CUSTOMER_FALLBACKS) {
      return {
        phone: '+917386185823',
        address: 'East Marredpally, Secunderabad',
        hours: '11 AM - 11 PM',
      };
    }
    return request('/api/contact');
  },

  getContactSubmissions: async () => {
    const token = getToken();
    const url = `${BASE_URL}/api/admin/contact-submissions`;
    const res = await dedupedFetch(url, {
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      }
    });
    const payload = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new ApiRequestError(payload.message || payload.error || `Request failed (${res.status})`, {
        status: res.status,
        payload,
        url
      });
    }
    return payload;
  },

  markSubmissionRead: async (id) => {
    const token = getToken();
    const url = `${BASE_URL}/api/admin/contact-submissions/${id}/read`;
    const res = await fetchWithRetry(url, {
      method: 'PATCH',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      }
    });
    const payload = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new ApiRequestError(payload.message || payload.error || `Request failed (${res.status})`, {
        status: res.status,
        payload,
        url
      });
    }
    return payload;
  },

  deleteSubmission: async (id) => {
    const token = getToken();
    const url = `${BASE_URL}/api/admin/contact-submissions/${id}`;
    const res = await fetchWithRetry(url, {
      method: 'DELETE',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      }
    });
    const payload = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new ApiRequestError(payload.message || payload.error || `Request failed (${res.status})`, {
        status: res.status,
        payload,
        url
      });
    }
    return payload;
  },

  createReservation: async (payload) => {
    const idempotencyKey = payload.idempotency_key || crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`;
    return request('/api/reservations', {
      method: 'POST',
      headers: { 'Idempotency-Key': idempotencyKey },
      body: JSON.stringify(normalizeReservationPayload(payload)),
    });
  },

  getReservations: async () => {
    const data = await request('/api/admin/reservations');
    const reservations = Array.isArray(data) ? data : data?.reservations || [];
    return reservations.map(normalizeReservation);
  },

  updateReservation: async (id, status) => {
    const statusMap = {
      New: 'confirmed',
      Confirmed: 'confirmed',
      Completed: 'completed',
      Cancelled: 'cancelled',
    };
    const data = await request(`/api/admin/reservations/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status: statusMap[status] || String(status).toLowerCase() }),
    });
    return normalizeReservation(data);
  },

  deleteReservation: async (id) => {
    return request(`/api/admin/reservations/${id}`, { method: 'DELETE' });
  },

  getOrderPauseStatus: async () => {
    if (USE_DEV_CUSTOMER_FALLBACKS) return { paused: false };
    return request('/api/orders/status');
  },

  getAdminOrderPauseStatus: async () => {
    return request('/api/admin/pause-orders');
  },

  setOrderPauseStatus: async (paused) => {
    return request('/api/admin/pause-orders', {
      method: 'POST',
      body: JSON.stringify({ paused }),
    });
  },

  // POS Endpoints
  getPosCurrentShift: async () => {
    return request('/api/pos/shifts/current');
  },

  openPosShift: async (payload) => {
    return request('/api/pos/shifts/open', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  closePosShift: async (payload) => {
    return request('/api/pos/shifts/close', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  // ---------- Staff PIN Authentication ----------
  authenticateStaffPin: async (employeeCode, pin) => {
    return request('/api/pos/auth/pin', {
      method: 'POST',
      body: JSON.stringify({ employee_code: employeeCode, pin }),
      rawResponse: true,
    });
  },

  getPosMenu: async () => {
    return request('/api/pos/menu');
  },

  getPosTables: async () => {
    return request('/api/pos/tables');
  },

  createPosOrder: async (payload) => {
    return request('/api/pos/orders', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  settlePosOrder: async (orderId, payload) => {
    return request(`/api/pos/orders/${orderId}/settle`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  createPosOrderSplits: async (orderId, payload) => {
    return request(`/api/pos/orders/${orderId}/splits`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getPosOrderSplits: async (orderId) => {
    return request(`/api/pos/orders/${orderId}/splits`);
  },

  deletePosOrderSplits: async (orderId) => {
    return request(`/api/pos/orders/${orderId}/splits`, {
      method: 'DELETE',
    });
  },

  createPosOrderPayment: async (orderId, payload) => {
    return request(`/api/pos/orders/${orderId}/payments`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getPosOrderPayments: async (orderId) => {
    return request(`/api/pos/orders/${orderId}/payments`);
  },

  refundPosPayment: async (paymentId, payload) => {
    return request(`/api/pos/payments/${paymentId}/refund`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getRecentPosOrders: async () => {
    return request('/api/pos/recent');
  },

  // ==========================================
  // PHASE 3B: INVENTORY, RECIPES & PROCUREMENT
  // ==========================================
  getRawMaterials: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/inventory/materials${qs ? `?${qs}` : ''}`);
  },

  createRawMaterial: async (data) => {
    return request('/api/inventory/materials', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  getInventoryBatches: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/inventory/batches${qs ? `?${qs}` : ''}`);
  },

  getInventoryValuation: async () => {
    return request('/api/inventory/valuation');
  },

  getLowStockAlerts: async () => {
    return request('/api/inventory/low-stock');
  },

  getStockTransactions: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/inventory/transactions${qs ? `?${qs}` : ''}`);
  },

  recordStockAdjustment: async (data) => {
    return request('/api/inventory/adjustments', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  recordWastage: async (data) => {
    return request('/api/inventory/wastage', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  getStockCountSessions: async () => {
    return request('/api/inventory/stock-counts');
  },

  createStockCountSession: async (data) => {
    return request('/api/inventory/stock-counts', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  recordStockCountItem: async (sessionId, data) => {
    return request(`/api/inventory/stock-counts/${sessionId}/items`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  finalizeStockCountSession: async (sessionId, data = {}) => {
    return request(`/api/inventory/stock-counts/${sessionId}/finalize`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  // Recipes & Food Costing
  getRecipes: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/recipes${qs ? `?${qs}` : ''}`);
  },

  createRecipe: async (data) => {
    return request('/api/recipes', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  getRecipeDetail: async (recipeId) => {
    return request(`/api/recipes/${recipeId}`);
  },

  createRecipeVersion: async (recipeId, data) => {
    return request(`/api/recipes/${recipeId}/versions`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  getRecipeCost: async (recipeId) => {
    return request(`/api/recipes/${recipeId}/cost`);
  },

  getMenuEngineeringMatrix: async () => {
    return request('/api/recipes/menu-engineering');
  },

  // Procurement
  getSuppliers: async () => {
    return request('/api/procurement/suppliers');
  },

  createSupplier: async (data) => {
    return request('/api/procurement/suppliers', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  getPurchaseOrders: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/procurement/purchase-orders${qs ? `?${qs}` : ''}`);
  },

  createPurchaseOrder: async (data) => {
    return request('/api/procurement/purchase-orders', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  transitionPurchaseOrderStatus: async (poId, status) => {
    return request(`/api/procurement/purchase-orders/${poId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    });
  },

  getGoodsReceipts: async () => {
    return request('/api/procurement/goods-receipts');
  },

  processGoodsReceipt: async (data) => {
    return request('/api/procurement/goods-receipts', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  submitContact: async (payload) => {
    if (USE_DEV_CUSTOMER_FALLBACKS) {
      return { success: true, data: { ...payload, offlinePreview: true } };
    }
    const csrfToken = await ensureCsrfToken();
    const idempotencyKey = payload.idempotency_key || crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`;
    const res = await fetchWithRetry(`${BASE_URL}/api/contact`, {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        'Idempotency-Key': idempotencyKey,
        ...(csrfToken && { 'X-CSRF-Token': csrfToken }),
      },
      body: JSON.stringify(payload),
    });
    const responsePayload = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new ApiRequestError(
        responsePayload.msg || responsePayload.message || responsePayload.error || 'Contact submission failed',
        { status: res.status, payload: responsePayload, url: `${BASE_URL}/api/contact` },
      );
    }
    return responsePayload;
  },

  trackEvent: async (eventName, properties = {}) => {
    if (import.meta.env.DEV) console.debug('[trackEvent skipped]', eventName, properties);
  },

  applyCoupon: async () => {
    throw new Error('Code not recognized by the vault.');
  },

  // Phase 3C: Customer 360 & Identity
  getCustomers: async (q = '') => {
    return request(`/api/customers${q ? `?q=${encodeURIComponent(q)}` : ''}`);
  },

  getCustomer: async (id) => {
    return request(`/api/customers/${id}`);
  },

  updateCustomer: async (id, data) => {
    return request(`/api/customers/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  },

  mergeCustomers: async (sourceId, targetId) => {
    return request('/api/customers/merge', {
      method: 'POST',
      body: JSON.stringify({ source_id: sourceId, target_id: targetId }),
    });
  },

  // Phase 3C: Tiered Loyalty & Ledger
  getLoyaltyPolicy: async () => {
    return request('/api/loyalty/policy');
  },

  getLoyaltyLedger: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/loyalty/ledger${qs ? `?${qs}` : ''}`);
  },

  adjustLoyaltyPoints: async (data) => {
    return request('/api/loyalty/adjust', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  // Phase 3C: Coupons & Marketing Campaigns
  getCoupons: async () => {
    return request('/api/coupons');
  },

  validateCoupon: async (code, subtotalPaise) => {
    return request('/api/coupons/validate', {
      method: 'POST',
      body: JSON.stringify({ code, subtotal_paise: subtotalPaise }),
    });
  },

  getCampaigns: async () => {
    return request('/api/campaigns');
  },

  createCampaign: async (data) => {
    return request('/api/campaigns', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  getSegments: async () => {
    return request('/api/segments');
  },

  createSegment: async (data) => {
    return request('/api/segments', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  evaluateSegment: async (segmentId) => {
    return request(`/api/segments/${segmentId}/evaluate`, {
      method: 'POST',
    });
  },

  // Phase 3C: Growth Analytics & RFM
  getGrowthOverview: async () => {
    return request('/api/growth/overview');
  },

  getGrowthLoyalty: async () => {
    return request('/api/growth/loyalty');
  },

  getGrowthCoupons: async () => {
    return request('/api/growth/coupons');
  },

  getGrowthCampaigns: async () => {
    return request('/api/growth/campaigns');
  },

  getGrowthRfm: async () => {
    return request('/api/growth/rfm');
  },

  // Phase 4.2 & 4.5C: Enterprise Command Center, Group P&L & Franchise
  getEnterpriseCommandCenter: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/v1/enterprise/command-center${qs ? `?${qs}` : ''}`);
  },

  getEnterpriseGroupPnl: async (params = {}) => {
    const qs = typeof params === 'string' ? `month=${encodeURIComponent(params)}` : new URLSearchParams(params).toString();
    return request(`/api/v1/enterprise/group-pnl${qs ? `?${qs}` : ''}`);
  },

  getFranchiseAgreements: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/v1/enterprise/franchise/agreements${qs ? `?${qs}` : ''}`);
  },

  createFranchiseAgreement: async (data) => {
    return request('/api/v1/enterprise/franchise/agreements', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  getFranchiseRoyaltyLedgers: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/v1/enterprise/franchise/royalty/ledgers${qs ? `?${qs}` : ''}`);
  },

  calculateFranchiseRoyalty: async (data) => {
    return request('/api/v1/enterprise/franchise/royalty/calculate', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  recordFranchiseRoyaltyPayment: async (data) => {
    return request('/api/v1/enterprise/franchise/royalty/pay', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  getExecutiveDailyBriefing: async () => {
    return request('/api/v1/enterprise/briefing');
  },

  getEnterpriseAlerts: async () => {
    return request('/api/v1/enterprise/alerts');
  },

  // Phase 4.3: SaaS Onboarding
  getSaaSPlans: async () => {
    return request('/api/v1/saas/plans');
  },

  provisionTenant: async (data) => {
    return request('/api/v1/saas/provision', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  // Phase 4.4: Procurement & Central Kitchen
  // Suppliers
  listSuppliers: async () => request('/api/procurement/suppliers'),
  createSupplier: async (data) => request('/api/procurement/suppliers', { method: 'POST', body: JSON.stringify(data) }),
  getSupplier: async (id) => request(`/api/procurement/suppliers/${id}`),
  updateSupplier: async (id, data) => request(`/api/procurement/suppliers/${id}`, { method: 'PUT', body: JSON.stringify(data) }),

  // Purchase Orders
  listPurchaseOrders: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/procurement/purchase-orders${qs ? `?${qs}` : ''}`);
  },
  createPurchaseOrder: async (data) => request('/api/procurement/purchase-orders', { method: 'POST', body: JSON.stringify(data) }),
  getPurchaseOrder: async (id) => request(`/api/procurement/purchase-orders/${id}`),
  updatePurchaseOrderStatus: async (id, data) => request(`/api/procurement/purchase-orders/${id}/status`, { method: 'POST', body: JSON.stringify(data) }),

  // Goods Receipts
  listGoodsReceipts: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/procurement/goods-receipts${qs ? `?${qs}` : ''}`);
  },
  createGoodsReceipt: async (data) => request('/api/procurement/goods-receipts', { method: 'POST', body: JSON.stringify(data) }),
  getGoodsReceipt: async (id) => request(`/api/procurement/goods-receipts/${id}`),

  // Phase 4.5D: Multi-Brand & Virtual Brands
  getBrands: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/v1/enterprise/brands${qs ? `?${qs}` : ''}`);
  },
  createBrand: async (data) => request('/api/v1/enterprise/brands', { method: 'POST', body: JSON.stringify(data) }),
  getBrandPerformance: async (brandId) => request(`/api/v1/enterprise/brands/${brandId}/performance`),

  // Central Kitchen Facilities & Indents (Phase 4.5E)
  listCKFacilities: async () => request('/api/v1/central-kitchen/facilities'),
  registerCKFacility: async (data) => request('/api/v1/central-kitchen/facilities', { method: 'POST', body: JSON.stringify(data) }),
  listCKBatches: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/v1/central-kitchen/batches${qs ? `?${qs}` : ''}`);
  },
  createCKBatch: async (data) => request('/api/v1/central-kitchen/batches', { method: 'POST', body: JSON.stringify(data) }),

  // Inter-Outlet Transfers & Indents
  listTransfers: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/v1/central-kitchen/transfers${qs ? `?${qs}` : ''}`);
  },
  createTransferRequest: async (data) => request('/api/v1/central-kitchen/transfers', { method: 'POST', body: JSON.stringify(data) }),
  approveTransfer: async (id) => request(`/api/v1/central-kitchen/transfers/${id}/approve`, { method: 'POST' }),
  dispatchTransfer: async (id, data = {}) => request(`/api/v1/central-kitchen/transfers/${id}/dispatch`, { method: 'POST', body: JSON.stringify(data) }),
  receiveTransfer: async (id, data = {}) => request(`/api/v1/central-kitchen/transfers/${id}/receive`, { method: 'POST', body: JSON.stringify(data) }),

  // Workforce Operations (Phase 4.5C & 4.5D)
  getWorkforceEmployees: async () => request('/api/v1/workforce/employees'),
  registerWorkforceEmployee: async (data) => request('/api/v1/workforce/employees', { method: 'POST', body: JSON.stringify(data) }),
  getWorkforceTasks: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/v1/workforce/tasks${qs ? `?${qs}` : ''}`);
  },
  createWorkforceTask: async (data) => request('/api/v1/workforce/tasks', { method: 'POST', body: JSON.stringify(data) }),
  updateWorkforceTask: async (id, data) => request(`/api/v1/workforce/tasks/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  getWorkforceChecklists: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/v1/workforce/checklists${qs ? `?${qs}` : ''}`);
  },
  createWorkforceChecklist: async (data) => request('/api/v1/workforce/checklists', { method: 'POST', body: JSON.stringify(data) }),
  submitChecklistRun: async (data) => request('/api/v1/workforce/checklists/run', { method: 'POST', body: JSON.stringify(data) }),
  verifyChecklistRun: async (id, data) => request(`/api/v1/workforce/checklists/run/${id}/verify`, { method: 'POST', body: JSON.stringify(data) }),
  getChecklistRuns: async () => request('/api/v1/workforce/checklists/runs'),
  getShiftHandovers: async () => request('/api/v1/workforce/handover'),
  createShiftHandover: async (data) => request('/api/v1/workforce/handover', { method: 'POST', body: JSON.stringify(data) }),
  verifyShiftHandover: async (id, data) => request(`/api/v1/workforce/handover/${id}/verify`, { method: 'POST', body: JSON.stringify(data) }),
  getWorkforceAnalytics: async () => request('/api/v1/workforce/analytics'),
  getWorkforceRoster: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/v1/workforce/roster${qs ? `?${qs}` : ''}`);
  },
  scheduleWorkforceRoster: async (data) => request('/api/v1/workforce/roster', { method: 'POST', body: JSON.stringify(data) }),
  getWorkforceAttendance: async () => request('/api/v1/workforce/attendance'),
  clockInWorkforce: async (data) => request('/api/v1/workforce/clock-in', { method: 'POST', body: JSON.stringify(data) }),
  clockOutWorkforce: async (data) => request('/api/v1/workforce/clock-out', { method: 'POST', body: JSON.stringify(data) }),
  getWorkforcePayrollRuns: async () => request('/api/v1/workforce/payroll/runs'),
  executeWorkforcePayroll: async (data) => request('/api/v1/workforce/payroll/run', { method: 'POST', body: JSON.stringify(data) }),
  getWorkforceTipPools: async () => request('/api/v1/workforce/tip-pools'),
  calculateWorkforceTipPool: async (data) => request('/api/v1/workforce/tip-pool', { method: 'POST', body: JSON.stringify(data) }),

  // Hardware Fleet & Devices (Phase 4.6)
  getDevices: async () => request('/api/v1/developer/devices'),
  generatePairingCode: async (data) => request('/api/v1/developer/devices/pairing-code', { method: 'POST', body: JSON.stringify(data) }),
  claimPairingCode: async (pin) => request('/api/v1/developer/devices/claim', { method: 'POST', body: JSON.stringify({ pairing_pin: pin }) }),
  deactivateDevice: async (id) => request(`/api/v1/developer/devices/${id}/deactivate`, { method: 'POST' }),
  getPrinters: async () => request('/api/v1/developer/printers'),
  mapPrinter: async (data) => request('/api/v1/developer/printers', { method: 'POST', body: JSON.stringify(data) }),
  deletePrinter: async (id) => request(`/api/v1/developer/printers/${id}`, { method: 'DELETE' }),
  testPrinter: async (id) => request(`/api/v1/developer/printers/${id}/test`, { method: 'POST' }),

  // Audit & Operations Center (Phase 4.6)
  getAuditLogs: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/v1/developer/audit-logs${qs ? `?${qs}` : ''}`);
  },
  getFraudIncidents: async () => request('/api/v1/developer/fraud/incidents'),
  resolveFraudIncident: async (id, data) => request(`/api/v1/developer/fraud/incidents/${id}/resolve`, { method: 'POST', body: JSON.stringify(data) }),
  getOperationalAlerts: async () => request('/api/v1/enterprise/alerts'),
  getOrganizationSettings: async () => request('/api/v1/enterprise/organization'),
  updateOrganizationSettings: async (data) => request('/api/v1/enterprise/organization', { method: 'PUT', body: JSON.stringify(data) }),

  // Financial Command Center (Phase 4.8)
  getEodSummary: async (date) => request(`/api/v1/finance/eod/summary${date ? `?date=${date}` : ''}`),
  executeEodClose: async (data) => request('/api/v1/finance/eod/close', { method: 'POST', body: JSON.stringify(data) }),
  getCashReconciliation: async (date) => request(`/api/v1/finance/reconciliation/cash${date ? `?date=${date}` : ''}`),
  getPaymentReconciliation: async (date) => request(`/api/v1/finance/reconciliation/payments${date ? `?date=${date}` : ''}`),
  getFinancialPnl: async (month) => request(`/api/v1/finance/pnl${month ? `?month=${month}` : ''}`),

  // Offline POS & Hardware Sync (Phase 4.7)
  syncOfflineOrdersBatch: async (orders, deviceId = null) => request('/api/pos/sync/batch', { method: 'POST', body: JSON.stringify({ orders, device_id: deviceId }) }),
  getPrintJobs: async (status = 'queued') => request(`/api/pos/sync/print-jobs?status=${status}`),
  enqueuePrintJob: async (data) => request('/api/pos/sync/print-jobs', { method: 'POST', body: JSON.stringify(data) }),
  updatePrintJobStatus: async (jobId, status, errorMsg = null) => request(`/api/pos/sync/print-jobs/${jobId}/status`, { method: 'POST', body: JSON.stringify({ status, error_message: errorMsg }) }),
  getSyncHealth: async () => request('/api/pos/sync/health'),

  // JayaAI Restaurant Intelligence & Copilot (Phase 4.11)
  executeAiQuery: async (query) => request('/api/v1/ai/query', { method: 'POST', body: JSON.stringify({ query }) }),
  explainAiMetric: async (topic) => request('/api/v1/ai/explain', { method: 'POST', body: JSON.stringify({ topic }) }),
  previewAiAction: async (actionType, params = {}, reason = '') => request('/api/v1/ai/action/preview', { method: 'POST', body: JSON.stringify({ action_type: actionType, params, reason }) }),
  confirmAiAction: async (actionId) => request('/api/v1/ai/action/confirm', { method: 'POST', body: JSON.stringify({ action_id: actionId }) }),
  rollbackAiAction: async (actionId) => request('/api/v1/ai/action/rollback', { method: 'POST', body: JSON.stringify({ action_id: actionId }) }),
  getAiActionLogs: async (status = '', limit = 50) => request(`/api/v1/ai/action/logs?limit=${limit}${status ? `&status=${status}` : ''}`),
  getAiForecast: async (days = 7) => request(`/api/v1/ai/forecast?days=${days}`),
  getAiMenuMatrix: async () => request('/api/v1/ai/menu-matrix'),
  getAiChurnRisks: async () => request('/api/v1/ai/churn-risks'),
  getAiUpsellRules: async () => request('/api/v1/ai/upsell-rules'),
  stageVoiceOrder: async (speechText) => request('/api/v1/ai/voice-pos/stage', { method: 'POST', body: JSON.stringify({ speech_text: speechText }) }),

  // Developer Platform & Integrations Hub (Phase 4.9)
  getApiKeys: async () => request('/api/v1/developer/api-keys'),
  createApiKey: async (data) => request('/api/v1/developer/api-keys', { method: 'POST', body: JSON.stringify(data) }),
  revokeApiKey: async (id) => request(`/api/v1/developer/api-keys/${id}`, { method: 'DELETE' }),
  getWebhooks: async () => request('/api/v1/developer/webhooks'),
  createWebhook: async (data) => request('/api/v1/developer/webhooks', { method: 'POST', body: JSON.stringify(data) }),
  deleteWebhook: async (id) => request(`/api/v1/developer/webhooks/${id}`, { method: 'DELETE' }),
  getWebhookDeliveries: async (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/v1/developer/webhooks/deliveries${qs ? `?${qs}` : ''}`);
  },
  redeliverWebhook: async (id, data = {}) => request(`/api/v1/developer/webhooks/deliveries/${id}/redeliver`, { method: 'POST', body: JSON.stringify(data) }),
  testDispatchWebhook: async (data) => request('/api/v1/developer/webhooks/test-dispatch', { method: 'POST', body: JSON.stringify(data) }),
  getAggregatorChannels: async () => request('/api/v1/omnichannel/channels'),

  // SaaS Subscription & Quota Governance (Phase 4.12)
  getSaasPlans: async () => request('/api/v1/saas/plans'),
  getTenantSubscription: async () => request('/api/v1/saas/subscription'),
  updateTenantSubscription: async (tierCode, billingCycle = 'monthly') => request('/api/v1/saas/subscription', { method: 'POST', body: JSON.stringify({ tier_code: tierCode, billing_cycle: billingCycle }) }),
  getSubscriptionUsage: async () => request('/api/v1/saas/subscription/usage'),
  cancelTenantSubscription: async () => request('/api/v1/saas/subscription/cancel', { method: 'POST' }),
  getFeatureFlags: async () => request('/api/v1/saas/feature-flags'),
  setFeatureFlag: async (flagKey, isEnabled) => request('/api/v1/saas/feature-flags', { method: 'POST', body: JSON.stringify({ flag_key: flagKey, is_enabled: isEnabled }) }),

  // Organization & Hierarchy Settings
  getAuthHierarchy: async () => request('/v1/auth/hierarchy'),
  getOrganizationSettings: async () => request('/v1/enterprise/organization'),
  updateOrganizationSettings: async (data) => request('/v1/enterprise/organization', { method: 'PUT', body: JSON.stringify(data) }),
  getSettings: async () => request('/v1/enterprise/organization'),
  updateSettings: async (data) => request('/v1/enterprise/organization', { method: 'PUT', body: JSON.stringify(data) }),

  getSupabase: async () => {
    const { requireSupabase } = await import('../supabaseClient.js');
    return requireSupabase();
  },
};

export { api };
export default api;
