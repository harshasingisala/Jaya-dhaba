import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { 
  ArrowLeft, 
  Check, 
  CheckCircle2, 
  ChevronDown, 
  Clock, 
  Coins, 
  CreditCard, 
  Delete, 
  Flame, 
  HelpCircle, 
  History, 
  KeyRound, 
  Layers, 
  Loader2, 
  LogOut, 
  Maximize2, 
  Minimize2, 
  Moon, 
  Percent, 
  Phone, 
  Plus, 
  Printer, 
  QrCode, 
  Receipt, 
  RefreshCw, 
  Search, 
  Send, 
  Share2, 
  ShoppingBag, 
  Sparkles, 
  Tag, 
  Trash2, 
  User, 
  Utensils, 
  Volume2, 
  X,
  RotateCcw,
  Scissors,
  Split,
  Wifi,
  WifiOff,
  CloudDownload,
  AlertTriangle
} from 'lucide-react';
import api from '../../../api';
import { useToast } from '../../../components/Toast';
import { useStaff } from '../../../context/StaffContext';
import { playNewOrderSound, playTapSound, playFireKotSound, playSettleSound } from '../../../utils/adminAudio';
import { syncEngine } from '../../../utils/syncEngine';
import { enqueueOfflineOrder, getAllOfflineOrders, clearSyncedData } from '../../../utils/offlineStorage';
import { queueAndPrintReceipt, queueAndPrintKot } from '../../../utils/hardwareService';
import SplitBillModal from './SplitBillModal';
import MultiTenderPaymentSheet from './MultiTenderPaymentSheet';
import RefundModal from './RefundModal';
import PinEntryPad from './PinEntryPad';

// Order Channels
const CHANNELS = [
  { id: 'dine_in', label: 'Dine-In', icon: Utensils },
  { id: 'takeaway', label: 'Takeaway', icon: ShoppingBag },
  { id: 'delivery', label: 'Direct Delivery', icon: Send },
  { id: 'swiggy', label: 'Swiggy', icon: Tag },
  { id: 'zomato', label: 'Zomato', icon: Tag },
];

// Quick Rupee Denomination Chips
const CASH_DENOMINATIONS = [100, 200, 500, 2000];

function formatRupee(amount) {
  return `₹${Number(amount || 0).toLocaleString('en-IN')}`;
}

export default function FastPOS() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const paramTableId = searchParams.get('table_id');
  const { show: toast } = useToast();
  const { activeStaff, clearStaffSession } = useStaff();
  const [pinPadOpen, setPinPadOpen] = useState(false);

  // Master Data
  const [categories, setCategories] = useState([]);
  const [menuItems, setMenuItems] = useState([]);
  const [tables, setTables] = useState([]);
  const [loading, setLoading] = useState(true);

  // Active POS Shift
  const [activeShift, setActiveShift] = useState(null);
  const [shiftModalOpen, setShiftModalOpen] = useState(false);
  const [openingCashInput, setOpeningCashInput] = useState('2000');
  const [shiftNotesInput, setShiftNotesInput] = useState('');
  const [closingCashInput, setClosingCashInput] = useState('');
  const [shiftSubmitting, setShiftSubmitting] = useState(false);

  // Active Ticket State
  const [channel, setChannel] = useState('dine_in');
  const [selectedTable, setSelectedTable] = useState(null);
  const [customerName, setCustomerName] = useState('');
  const [customerPhone, setCustomerPhone] = useState('');
  const [waiterName, setWaiterName] = useState('Suresh');
  const [cartItems, setCartItems] = useState([]); // [{ id, menu_item_id, name, portion: 'full'|'half', unit_price, qty, note, cgst_rate, sgst_rate }]

  // Discount & Charges
  const [discountType, setDiscountType] = useState('fixed'); // 'fixed' | 'percent'
  const [discountValue, setDiscountValue] = useState(0);
  const [discountReason, setDiscountReason] = useState('');
  const [discountModalOpen, setDiscountModalOpen] = useState(false);
  const [parcelChargeEnabled, setParcelChargeEnabled] = useState(false);

  // Settlement & Tender
  const [paymentMethod, setPaymentMethod] = useState('cash'); // 'cash' | 'upi' | 'card' | 'split' | 'unpaid'
  const [cashTendered, setCashTendered] = useState('');
  const [paidOnlineInput, setPaidOnlineInput] = useState('');
  const [isSubmittingOrder, setIsSubmittingOrder] = useState(false);
  const [idempotencyKey, setIdempotencyKey] = useState(() => `pos-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`);
  const [recoveredDraft, setRecoveredDraft] = useState(null);

  // Search & Catalog Filter
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [dietaryFilter, setDietaryFilter] = useState('all'); // 'all' | 'veg' | 'non-veg'
  const searchInputRef = useRef(null);

  // Modals & Panels
  const [recentOrdersOpen, setRecentOrdersOpen] = useState(false);
  const [recentOrders, setRecentOrders] = useState([]);
  const [activeReceiptOrder, setActiveReceiptOrder] = useState(null);
  const [receiptModalOpen, setReceiptModalOpen] = useState(false);
  const [tablePickerOpen, setTablePickerOpen] = useState(false);
  const [lineNoteModalItem, setLineNoteModalItem] = useState(null);
  const [tempNoteText, setTempNoteText] = useState('');

  // Gate 3A.2 Splits, Multi-Tender & Refunds
  const [splitModalOpen, setSplitModalOpen] = useState(false);
  const [splitTargetOrder, setSplitTargetOrder] = useState(null);
  const [multiTenderOpen, setMultiTenderOpen] = useState(false);
  const [multiTenderTargetOrder, setMultiTenderTargetOrder] = useState(null);
  const [multiTenderTargetSplit, setMultiTenderTargetSplit] = useState(null);
  const [refundModalOpen, setRefundModalOpen] = useState(false);
  const [refundTargetOrder, setRefundTargetOrder] = useState(null);

  // Item Config / Modifier Drawer State
  const [configModalItem, setConfigModalItem] = useState(null);
  const [modalSelectedPortion, setModalSelectedPortion] = useState(null);
  const [modalSelectedModifiers, setModalSelectedModifiers] = useState({}); // { [groupId]: [optionId1, ...] }
  const [modalQty, setModalQty] = useState(1);
  const [modalSpecialNote, setModalSpecialNote] = useState('');

  // Offline Sync & Hardware State (Phase 4.7)
  const [syncState, setSyncState] = useState({
    isOnline: typeof navigator !== 'undefined' ? navigator.onLine : true,
    isSyncing: false,
    lastSyncAt: null,
    stats: { pendingOrders: 0, conflictOrders: 0, queuedPrintJobs: 0 },
  });
  const [syncDrawerOpen, setSyncDrawerOpen] = useState(false);
  const [offlineOrdersList, setOfflineOrdersList] = useState([]);

  useEffect(() => {
    const unsubscribe = syncEngine.subscribe((state) => {
      setSyncState(state);
    });
    syncEngine.startAutoSync(15000);
    return () => {
      unsubscribe();
      syncEngine.stopAutoSync();
    };
  }, []);

  const loadOfflineOrdersList = async () => {
    try {
      const all = await getAllOfflineOrders();
      setOfflineOrdersList(all.reverse());
    } catch (e) {
      console.warn('Failed to read offline orders list', e);
    }
  };

  const handleManualSync = async () => {
    const res = await syncEngine.syncNow();
    if (res?.success) {
      toast(`Sync complete! ${res.synced?.length || 0} orders reconciled.`, 'success');
      loadOfflineOrdersList();
    } else if (res?.error) {
      toast(`Sync error: ${res.error}`, 'error');
    }
  };

  // Clock
  const [currentTime, setCurrentTime] = useState(new Date());

  useEffect(() => {
    const timer = setInterval(() => setCurrentTime(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  // Auto-enable parcel charge on Takeaway
  useEffect(() => {
    if (channel === 'takeaway') {
      setParcelChargeEnabled(true);
    }
  }, [channel]);

  // Check for unsent draft ticket on mount
  useEffect(() => {
    try {
      const rawDraft = localStorage.getItem('jd_pos_draft_ticket');
      if (rawDraft) {
        const parsed = JSON.parse(rawDraft);
        if (Array.isArray(parsed?.cartItems) && parsed.cartItems.length > 0) {
          setRecoveredDraft(parsed);
        }
      }
    } catch (e) {
      console.warn('Error reading pos draft ticket:', e);
    }
  }, []);

  // Autosave active ticket as draft in localStorage
  useEffect(() => {
    if (cartItems.length > 0) {
      try {
        localStorage.setItem(
          'jd_pos_draft_ticket',
          JSON.stringify({
            channel,
            selectedTable,
            customerName,
            customerPhone,
            waiterName,
            cartItems,
            discountType,
            discountValue,
            discountReason,
            parcelChargeEnabled,
            paymentMethod,
            idempotencyKey,
            savedAt: new Date().toISOString(),
          })
        );
      } catch (e) {
        console.warn('Could not save draft ticket:', e);
      }
    } else {
      try {
        localStorage.removeItem('jd_pos_draft_ticket');
      } catch (e) {}
    }
  }, [
    cartItems,
    channel,
    selectedTable,
    customerName,
    customerPhone,
    waiterName,
    discountType,
    discountValue,
    discountReason,
    parcelChargeEnabled,
    paymentMethod,
    idempotencyKey,
  ]);

  // Load Initial Master Data & Shift
  const loadInitialData = useCallback(async () => {
    try {
      setLoading(true);
      const [shiftRes, menuRes, tablesRes] = await Promise.all([
        api.getPosCurrentShift(),
        api.getPosMenu(),
        api.getPosTables(),
      ]);

      if (shiftRes?.shift) {
        setActiveShift(shiftRes.shift);
      } else {
        setActiveShift(null);
      }

      if (menuRes?.items) {
        setCategories(menuRes.categories || []);
        setMenuItems(menuRes.items || []);
      }

      if (tablesRes?.tables) {
        setTables(tablesRes.tables || []);
      }
    } catch (err) {
      console.error('POS initialization error:', err);
      toast('Failed to load menu or shift data', 'error');
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    loadInitialData();
  }, [loadInitialData]);

  // Auto-select table context from URL parameter (e.g. from Floor Map)
  useEffect(() => {
    if (paramTableId && tables.length > 0) {
      const found = tables.find((t) => String(t.id) === String(paramTableId));
      if (found) {
        setSelectedTable(found);
        setChannel('dine_in');
      }
    }
  }, [paramTableId, tables]);


  // Filtered Menu Items
  const filteredItems = useMemo(() => {
    return menuItems.filter((item) => {
      // Category filter
      if (selectedCategory !== 'all' && item.category_id !== selectedCategory) {
        return false;
      }
      // Veg/Non-veg filter
      if (dietaryFilter === 'veg' && !item.is_veg) return false;
      if (dietaryFilter === 'non-veg' && item.is_veg) return false;

      // Search query
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase().trim();
        const matchesName = item.name.toLowerCase().includes(q);
        const matchesCategory = item.category_name?.toLowerCase().includes(q);
        return matchesName || matchesCategory;
      }

      return true;
    });
  }, [menuItems, selectedCategory, dietaryFilter, searchQuery]);

  // Smart Dish Suggestions (complementary add-ons based on cart items)
  const smartSuggestions = useMemo(() => {
    if (cartItems.length === 0 || menuItems.length === 0) return [];
    const cartMenuItemIds = new Set(cartItems.map((x) => x.menu_item_id));
    return menuItems
      .filter((item) => !cartMenuItemIds.has(item.id))
      .slice(0, 5);
  }, [cartItems, menuItems]);

  // Direct Add for Items Without Modifiers
  const handleDirectAddItem = (item, portionObj = null) => {
    playTapSound();
    const pName = portionObj ? portionObj.name : 'full';
    const pId = portionObj?.id || null;
    const pPrice = portionObj ? Number(portionObj.price) : Number(item.price_full || item.price || 0);
    const cartItemId = `${item.id}-${pName}`;

    setCartItems((prev) => {
      const existing = prev.find((x) => x.id === cartItemId && (!x.modifiers || x.modifiers.length === 0));
      if (existing) {
        return prev.map((x) => x.id === cartItemId ? { ...x, qty: x.qty + 1 } : x);
      }
      return [
        ...prev,
        {
          id: cartItemId,
          menu_item_id: item.id,
          name: item.name,
          portion: pName,
          portion_id: pId,
          modifiers: [],
          unit_price: pPrice,
          qty: 1,
          note: '',
          cgst_rate: item.cgst_rate || 2.5,
          sgst_rate: item.sgst_rate || 2.5,
        },
      ];
    });
  };

  // Open Modifier & Portion Configuration Drawer
  const handleOpenItemConfig = (item, initialPortion = null) => {
    playTapSound();
    let defPortion = null;
    if (initialPortion) {
      defPortion = initialPortion;
    } else if (item.portions && item.portions.length > 0) {
      defPortion = item.portions.find((p) => p.is_default) || item.portions[0];
    } else if (item.has_half) {
      defPortion = { name: 'full', price: item.price_full || item.price };
    } else {
      defPortion = { name: 'full', price: item.price };
    }

    const initialMods = {};
    (item.modifier_groups || []).forEach((group) => {
      const defaults = (group.options || []).filter((opt) => opt.is_default).map((opt) => opt.id);
      if (defaults.length > 0) {
        initialMods[group.id] = defaults;
      } else if (group.is_required && (group.min_selection || 1) === 1 && (group.options || []).length > 0) {
        initialMods[group.id] = [group.options[0].id];
      } else {
        initialMods[group.id] = [];
      }
    });

    setConfigModalItem(item);
    setModalSelectedPortion(defPortion);
    setModalSelectedModifiers(initialMods);
    setModalQty(1);
    setModalSpecialNote('');
  };

  const toggleModifierOption = (groupId, optionId, maxSelection = 1) => {
    playTapSound();
    setModalSelectedModifiers((prev) => {
      const current = prev[groupId] || [];
      if (maxSelection === 1) {
        return { ...prev, [groupId]: [optionId] };
      }
      if (current.includes(optionId)) {
        return { ...prev, [groupId]: current.filter((id) => id !== optionId) };
      }
      if (maxSelection && current.length >= maxSelection) {
        toast(`Maximum ${maxSelection} option(s) allowed for this group`, 'error');
        return prev;
      }
      return { ...prev, [groupId]: [...current, optionId] };
    });
  };

  const handleAddConfiguredItem = () => {
    if (!configModalItem) return;
    playTapSound();

    // Verify required modifier groups
    for (const group of configModalItem.modifier_groups || []) {
      const selected = modalSelectedModifiers[group.id] || [];
      const minNeeded = group.is_required ? (group.min_selection || 1) : 0;
      if (selected.length < minNeeded) {
        toast(`Please select at least ${minNeeded} option(s) for "${group.name}"`, 'error');
        return;
      }
      if (group.max_selection && selected.length > group.max_selection) {
        toast(`At most ${group.max_selection} option(s) allowed for "${group.name}"`, 'error');
        return;
      }
    }

    const pName = modalSelectedPortion?.name || 'full';
    const pId = modalSelectedPortion?.id || null;
    const basePrice = Number(modalSelectedPortion?.price ?? configModalItem.price ?? 0);

    const chosenModifiers = [];
    let modifierUpcharge = 0;
    (configModalItem.modifier_groups || []).forEach((group) => {
      const selectedIds = new Set(modalSelectedModifiers[group.id] || []);
      (group.options || []).forEach((opt) => {
        if (selectedIds.has(opt.id)) {
          chosenModifiers.push({
            modifier_option_id: opt.id,
            name: opt.name,
            price: Number(opt.price || 0),
            group_name: group.name,
            qty: 1,
          });
          modifierUpcharge += Number(opt.price || 0);
        }
      });
    });

    const unitPrice = basePrice + modifierUpcharge;
    const modKey = chosenModifiers.map((m) => m.modifier_option_id).sort().join('_');
    const cartItemId = `${configModalItem.id}-${pName}${modKey ? `-${modKey}` : ''}`;

    setCartItems((prev) => {
      const existing = prev.find((x) => x.id === cartItemId);
      if (existing) {
        return prev.map((x) => x.id === cartItemId ? { ...x, qty: x.qty + modalQty } : x);
      }
      return [
        ...prev,
        {
          id: cartItemId,
          menu_item_id: configModalItem.id,
          name: configModalItem.name,
          portion: pName,
          portion_id: pId,
          modifiers: chosenModifiers,
          unit_price: unitPrice,
          qty: modalQty,
          note: modalSpecialNote.trim(),
          cgst_rate: configModalItem.cgst_rate || 2.5,
          sgst_rate: configModalItem.sgst_rate || 2.5,
        },
      ];
    });

    setConfigModalItem(null);
  };

  // Backward-compatible handleAddItem
  const handleAddItem = (item, portion = 'full') => {
    if (item.has_modifiers) {
      handleOpenItemConfig(item);
    } else {
      let portionObj = null;
      if (item.portions && item.portions.length > 0) {
        portionObj = item.portions.find((p) => p.name.toLowerCase() === portion.toLowerCase()) || item.portions[0];
      } else if (portion === 'half' && item.price_half) {
        portionObj = { name: 'half', price: item.price_half };
      } else {
        portionObj = { name: 'full', price: item.price_full || item.price };
      }
      handleDirectAddItem(item, portionObj);
    }
  };

  const handleUpdateQty = (cartItemId, delta) => {
    setCartItems((prev) => {
      return prev
        .map((item) => {
          if (item.id === cartItemId) {
            const newQty = item.qty + delta;
            return newQty > 0 ? { ...item, qty: newQty } : null;
          }
          return item;
        })
        .filter(Boolean);
    });
  };

  const handleRemoveItem = (cartItemId) => {
    setCartItems((prev) => prev.filter((x) => x.id !== cartItemId));
  };

  const clearTicket = () => {
    setCartItems([]);
    setSelectedTable(null);
    setDiscountValue(0);
    setDiscountReason('');
    setCashTendered('');
    setPaidOnlineInput('');
    setCustomerName('');
    setCustomerPhone('');
    setIdempotencyKey(`pos-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`);
    try {
      localStorage.removeItem('jd_pos_draft_ticket');
    } catch (e) {}
  };

  const handleRestoreDraft = () => {
    if (!recoveredDraft) return;
    if (recoveredDraft.channel) setChannel(recoveredDraft.channel);
    if (recoveredDraft.selectedTable) setSelectedTable(recoveredDraft.selectedTable);
    if (recoveredDraft.customerName) setCustomerName(recoveredDraft.customerName);
    if (recoveredDraft.customerPhone) setCustomerPhone(recoveredDraft.customerPhone);
    if (recoveredDraft.waiterName) setWaiterName(recoveredDraft.waiterName);
    if (Array.isArray(recoveredDraft.cartItems)) setCartItems(recoveredDraft.cartItems);
    if (recoveredDraft.discountType) setDiscountType(recoveredDraft.discountType);
    if (recoveredDraft.discountValue) setDiscountValue(recoveredDraft.discountValue);
    if (recoveredDraft.discountReason) setDiscountReason(recoveredDraft.discountReason);
    if (recoveredDraft.parcelChargeEnabled !== undefined) setParcelChargeEnabled(recoveredDraft.parcelChargeEnabled);
    if (recoveredDraft.paymentMethod) setPaymentMethod(recoveredDraft.paymentMethod);
    if (recoveredDraft.idempotencyKey) setIdempotencyKey(recoveredDraft.idempotencyKey);
    setRecoveredDraft(null);
    toast('Unsent draft ticket restored. Please review before sending.', 'info');
  };

  const handleDiscardDraft = () => {
    try {
      localStorage.removeItem('jd_pos_draft_ticket');
    } catch (e) {}
    setRecoveredDraft(null);
    toast('Saved draft ticket discarded.', 'info');
  };

  // Financial Calculations
  const calculations = useMemo(() => {
    let subtotal = 0;
    let tax = 0;

    cartItems.forEach((item) => {
      const lineTotal = item.unit_price * item.qty;
      subtotal += lineTotal;
      const combinedRate = (item.cgst_rate + item.sgst_rate) / 100;
      tax += Math.round(lineTotal * combinedRate);
    });

    let discountAmount = 0;
    if (discountType === 'percent') {
      discountAmount = Math.round((subtotal * Math.min(100, Math.max(0, Number(discountValue) || 0))) / 100);
    } else {
      discountAmount = Math.min(subtotal, Math.max(0, Number(discountValue) || 0));
    }

    const parcelCharge = parcelChargeEnabled ? Math.max(15, cartItems.length * 10) : 0;
    const taxableSubtotal = Math.max(0, subtotal - discountAmount);
    const rawTotal = taxableSubtotal + tax + parcelCharge;
    const grandTotal = Math.round(rawTotal);
    const roundOff = grandTotal - rawTotal;

    return {
      subtotal,
      discountAmount,
      tax,
      parcelCharge,
      roundOff,
      grandTotal,
    };
  }, [cartItems, discountType, discountValue, parcelChargeEnabled]);

  // Cash Tender & Change
  const tenderCalculations = useMemo(() => {
    const total = calculations.grandTotal;
    const tendered = Number(cashTendered) || 0;
    const change = Math.max(0, tendered - total);
    return { tendered, change };
  }, [calculations.grandTotal, cashTendered]);

  // Open Shift
  const handleOpenShift = async () => {
    try {
      setShiftSubmitting(true);
      const res = await api.openPosShift({
        opening_cash: Number(openingCashInput) || 0,
        notes: shiftNotesInput,
        opened_by_name: 'Counter Cashier',
      });
      if (res?.shift) {
        setActiveShift(res.shift);
        setShiftModalOpen(false);
        toast(`Shift opened with ${formatRupee(res.shift.opening_cash)} float`, 'success');
      }
    } catch (err) {
      toast(err.message || 'Failed to open shift', 'error');
    } finally {
      setShiftSubmitting(false);
    }
  };

  // Close Shift
  const handleCloseShift = async () => {
    try {
      setShiftSubmitting(true);
      const res = await api.closePosShift({
        closing_cash_declared: Number(closingCashInput) || 0,
        notes: shiftNotesInput,
      });
      if (res?.shift) {
        setActiveShift(null);
        setShiftModalOpen(false);
        toast(`Shift closed! Variance: ${formatRupee(res.summary?.variance || 0)}`, 'info');
      }
    } catch (err) {
      toast(err.message || 'Failed to close shift', 'error');
    } finally {
      setShiftSubmitting(false);
    }
  };

  // Submit Order (Settle & Print)
  const handleSettleOrder = async ({ autoPrint = false }) => {
    if (cartItems.length === 0) {
      toast('Add at least one item to bill', 'error');
      return;
    }

    if (channel === 'dine_in' && !selectedTable) {
      toast('Please assign a table for Dine-In order', 'error');
      setTablePickerOpen(true);
      return;
    }

    try {
      setIsSubmittingOrder(true);
      const payload = {
        idempotency_key: idempotencyKey,
        channel,
        table_id: selectedTable?.id || null,
        table_label: selectedTable?.label || '',
        customer_name: customerName || (channel === 'dine_in' ? `Table ${selectedTable?.label}` : 'Counter Customer'),
        customer_phone: customerPhone,
        waiter_name: waiterName,
        cashier_name: activeShift?.opened_by_name || 'Cashier',
        discount_amount: calculations.discountAmount,
        discount_reason: discountReason || (calculations.discountAmount > 0 ? 'Cashier Discretion' : ''),
        parcel_charge: calculations.parcelCharge,
        payment_method: paymentMethod,
        paid_cash: paymentMethod === 'cash' ? (Number(cashTendered) || calculations.grandTotal) : 0,
        paid_online: paymentMethod === 'upi' || paymentMethod === 'card' ? calculations.grandTotal : (Number(paidOnlineInput) || 0),
        change_returned: paymentMethod === 'cash' ? tenderCalculations.change : 0,
        send_to_kitchen: true,
        items: cartItems.map((it) => ({
          menu_item_id: it.menu_item_id,
          portion: it.portion,
          portion_id: it.portion_id || null,
          modifiers: (it.modifiers || []).map((m) => ({
            modifier_option_id: m.modifier_option_id || m.id,
            qty: m.qty || 1,
          })),
          qty: it.qty,
          unit_price: it.unit_price,
          special_note: it.note,
        })),
      };

      // Offline Fallback Guard (Phase 4.7)
      if (!syncState.isOnline || !navigator.onLine) {
        const offRecord = await enqueueOfflineOrder({
          ...payload,
          subtotal: calculations.subtotal,
          tax: calculations.tax,
          total: calculations.grandTotal,
        });
        await queueAndPrintReceipt(
          { ...payload, subtotal: calculations.subtotal, tax: calculations.tax, total: calculations.grandTotal },
          { name: 'Jaya Dhaba' }
        );
        playNewOrderSound();
        toast(`Offline Order #${offRecord.offline_ref} saved locally & queued for sync!`, 'info');
        clearTicket();
        return;
      }

      const res = await api.createPosOrder(payload);
      if (res?.success && res.order) {
        playNewOrderSound();
        const msg = res.idempotent_replay
          ? `Order #${res.order.order_number} already submitted (Safe replay)`
          : `Order #${res.order.order_number} billed successfully!`;
        toast(msg, 'success');

        // Set receipt modal
        setActiveReceiptOrder(res.order);
        if (autoPrint) {
          setReceiptModalOpen(true);
          setTimeout(() => {
            window.print();
          }, 300);
        } else {
          setReceiptModalOpen(true);
        }

        // Reset ticket
        clearTicket();
        // Refresh tables
        api.getPosTables().then((tRes) => {
          if (tRes?.tables) setTables(tRes.tables);
        });
      }
    } catch (err) {
      console.error('Order settlement failed:', err);
      if (!navigator.onLine || err.message?.includes('fetch') || err.message?.includes('Network') || err.message?.includes('Failed')) {
        const offRecord = await enqueueOfflineOrder({
          idempotency_key: idempotencyKey,
          channel,
          table_id: selectedTable?.id || null,
          table_label: selectedTable?.label || '',
          customer_name: customerName || (channel === 'dine_in' ? `Table ${selectedTable?.label}` : 'Counter Customer'),
          customer_phone: customerPhone,
          waiter_name: waiterName,
          cashier_name: activeShift?.opened_by_name || 'Cashier',
          discount_amount: calculations.discountAmount,
          discount_reason: discountReason || '',
          parcel_charge: calculations.parcelCharge,
          payment_method: paymentMethod,
          paid_cash: paymentMethod === 'cash' ? (Number(cashTendered) || calculations.grandTotal) : 0,
          paid_online: paymentMethod === 'upi' || paymentMethod === 'card' ? calculations.grandTotal : (Number(paidOnlineInput) || 0),
          change_returned: paymentMethod === 'cash' ? tenderCalculations.change : 0,
          send_to_kitchen: true,
          items: cartItems.map((it) => ({
            menu_item_id: it.menu_item_id,
            portion: it.portion,
            portion_id: it.portion_id || null,
            qty: it.qty,
            unit_price: it.unit_price,
            special_note: it.note,
          })),
          subtotal: calculations.subtotal,
          tax: calculations.tax,
          total: calculations.grandTotal,
        });
        await queueAndPrintReceipt(
          { total: calculations.grandTotal, subtotal: calculations.subtotal, tax: calculations.tax, items: cartItems, payment_method: paymentMethod },
          { name: 'Jaya Dhaba' }
        );
        playNewOrderSound();
        toast(`Network unreachable. Order saved locally (#${offRecord.offline_ref}) and queued for sync!`, 'info');
        clearTicket();
        return;
      }
      toast(err.message || 'Submission failed. Ticket draft and idempotency key preserved. Verify before retrying.', 'error');
    } finally {
      setIsSubmittingOrder(false);
    }
  };

  // Send KOT Only (Fire to Kitchen Stations without Settling)
  const handleSendKotOnly = async () => {
    if (cartItems.length === 0) {
      toast('Add at least one item to fire KOT', 'error');
      return;
    }

    if (channel === 'dine_in' && !selectedTable) {
      toast('Please assign a table for Dine-In KOT', 'error');
      setTablePickerOpen(true);
      return;
    }

    try {
      setIsSubmittingOrder(true);
      const activeOrderId = selectedTable?.active_order?.order_id;

      if (activeOrderId) {
        // Send Add-On KOT to existing occupied table order
        const res = await api.post('/api/kots/add-on', {
          order_id: activeOrderId,
          items: cartItems.map((it) => ({
            menu_item_id: it.menu_item_id,
            portion: it.portion,
            portion_id: it.portion_id || null,
            qty: it.qty,
            special_note: it.note,
          })),
        });

        if (res.data?.success) {
          playNewOrderSound();
          toast('Add-On KOT fired to kitchen stations!', 'success');
          clearTicket();
          loadInitialData();
        }
      } else {
        // Create new running order & fire KOTs
        const payload = {
          idempotency_key: idempotencyKey,
          channel,
          table_id: selectedTable?.id || null,
          table_label: selectedTable?.label || '',
          customer_name: customerName || (channel === 'dine_in' ? `Table ${selectedTable?.label}` : 'Counter Customer'),
          customer_phone: customerPhone,
          waiter_name: waiterName,
          cashier_name: activeShift?.opened_by_name || 'Cashier',
          discount_amount: calculations.discountAmount,
          discount_reason: discountReason || '',
          parcel_charge: calculations.parcelCharge,
          payment_method: 'unpaid',
          send_to_kitchen: true,
          items: cartItems.map((it) => ({
            menu_item_id: it.menu_item_id,
            portion: it.portion,
            portion_id: it.portion_id || null,
            modifiers: (it.modifiers || []).map((m) => ({
              modifier_option_id: m.modifier_option_id || m.id,
              qty: m.qty || 1,
            })),
            qty: it.qty,
            unit_price: it.unit_price,
            special_note: it.note,
          })),
        };

        const res = await api.createPosOrder(payload);
        if (res?.success && res.order) {
          playNewOrderSound();
          toast(`Table ${selectedTable?.label || 'ticket'} dispatched & KOTs fired to kitchen!`, 'success');
          clearTicket();
          loadInitialData();
        }
      }
    } catch (err) {
      console.error('KOT dispatch failed:', err);
      toast(err.response?.data?.message || err.message || 'Failed to dispatch KOT', 'error');
    } finally {
      setIsSubmittingOrder(false);
    }
  };

  // WhatsApp Receipt Deep Link
  const handleSendWhatsApp = (order) => {
    const targetOrder = order || activeReceiptOrder;
    const phone = targetOrder?.guest_phone || customerPhone;
    if (!phone) {
      toast('Please enter customer phone number', 'info');
      return;
    }

    const cleanPhone = phone.replace(/\D/g, '').slice(-10);
    const textLines = [
      `*JAYA DHABA - BILL RECEIPT*`,
      `Order: #${targetOrder.order_number || targetOrder.id?.slice(0, 6)}`,
      `Table/Type: ${targetOrder.table_label || targetOrder.channel || 'Counter'}`,
      `Date: ${new Date().toLocaleDateString('en-IN')} ${new Date().toLocaleTimeString('en-IN')}`,
      `--------------------------------`,
      ...(targetOrder.items || []).map((it) => `${it.qty}x ${it.name} (${it.special_note || 'Std'}) = ${formatRupee(it.unit_price * it.qty)}`),
      `--------------------------------`,
      `Subtotal: ${formatRupee(targetOrder.subtotal)}`,
      targetOrder.discount_amount ? `Discount: -${formatRupee(targetOrder.discount_amount)}` : null,
      `GST: ${formatRupee(targetOrder.tax)}`,
      targetOrder.parcel_charge ? `Parcel: ${formatRupee(targetOrder.parcel_charge)}` : null,
      `*TOTAL PAID: ${formatRupee(targetOrder.total)}* (${(targetOrder.payment_method || 'CASH').toUpperCase()})`,
      `--------------------------------`,
      `Thank you for dining with us! Come back soon.`,
    ].filter(Boolean).join('\n');

    const url = `https://wa.me/91${cleanPhone}?text=${encodeURIComponent(textLines)}`;
    window.open(url, '_blank');
  };

  // Open Split Bill Modal (Gate 3A.2 6-Mode Splitter)
  const handleOpenSplitBill = async () => {
    const activeOrderId = selectedTable?.active_order?.order_id;
    if (activeOrderId) {
      setSplitTargetOrder({
        id: activeOrderId,
        order_number: selectedTable.active_order.order_number,
        total: calculations.grandTotal,
        items: cartItems.map((it) => ({
          id: it.id,
          name: it.name,
          portion: it.portion,
          unit_price: it.unit_price,
          qty: it.qty,
        })),
      });
      setSplitModalOpen(true);
      return;
    }

    if (cartItems.length === 0) {
      toast('Add items to ticket or select an active table to split bill', 'error');
      return;
    }

    try {
      setIsSubmittingOrder(true);
      const payload = {
        idempotency_key: idempotencyKey,
        channel,
        table_id: selectedTable?.id || null,
        table_label: selectedTable?.label || '',
        customer_name: customerName || (channel === 'dine_in' ? `Table ${selectedTable?.label || ''}` : 'Counter Customer'),
        customer_phone: customerPhone,
        waiter_name: waiterName,
        cashier_name: activeShift?.opened_by_name || 'Cashier',
        discount_amount: calculations.discountAmount,
        discount_reason: discountReason || '',
        parcel_charge: calculations.parcelCharge,
        payment_method: 'unpaid',
        send_to_kitchen: false,
        items: cartItems.map((it) => ({
          menu_item_id: it.menu_item_id,
          portion: it.portion,
          portion_id: it.portion_id || null,
          modifiers: (it.modifiers || []).map((m) => ({
            modifier_option_id: m.modifier_option_id || m.id,
            qty: m.qty || 1,
          })),
          qty: it.qty,
          unit_price: it.unit_price,
          special_note: it.note,
        })),
      };

      const res = await api.createPosOrder(payload);
      if (res?.success && res.order) {
        setSplitTargetOrder(res.order);
        setSplitModalOpen(true);
        toast(`Order #${res.order.order_number} created. Configure bill splits below.`, 'success');
        clearTicket();
        loadInitialData();
      }
    } catch (err) {
      console.error('Failed to create order for split:', err);
      toast(err.message || 'Could not initiate split', 'error');
    } finally {
      setIsSubmittingOrder(false);
    }
  };

  // Open Recent Orders
  const handleOpenRecent = async () => {
    try {
      const res = await api.getRecentPosOrders();
      if (res?.orders) setRecentOrders(res.orders);
      setRecentOrdersOpen(true);
    } catch (err) {
      toast('Failed to load recent orders', 'error');
    }
  };

  // Keyboard Shortcuts Listener
  useEffect(() => {
    const handleKeyDown = (e) => {
      // Ignore when typing inside standard text inputs (unless shortcut key with Ctrl/Alt or Escape)
      const isInput = ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName);

      if (e.key === '/' && !isInput) {
        e.preventDefault();
        searchInputRef.current?.focus();
        return;
      }

      if (e.key === 'Escape') {
        setDiscountModalOpen(false);
        setShiftModalOpen(false);
        setRecentOrdersOpen(false);
        setReceiptModalOpen(false);
        setTablePickerOpen(false);
        setLineNoteModalItem(null);
        setConfigModalItem(null);
        setSplitModalOpen(false);
        setMultiTenderOpen(false);
        setRefundModalOpen(false);
        return;
      }

      if (e.key === 'F2') {
        e.preventDefault();
        clearTicket();
        toast('New ticket initialized', 'info');
        return;
      }

      if (e.key === 'F4') {
        e.preventDefault();
        setTablePickerOpen((prev) => !prev);
        return;
      }

      if (e.key === 'F7') {
        e.preventDefault();
        handleSendKotOnly();
        return;
      }

      if (e.key === 'F8') {
        e.preventDefault();
        handleOpenSplitBill();
        return;
      }

      if (e.key === 'F9') {
        e.preventDefault();
        handleSettleOrder({ autoPrint: false });
        return;
      }

      if (e.key === 'F10') {
        e.preventDefault();
        handleSettleOrder({ autoPrint: true });
        return;
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [
    handleSendKotOnly,
    handleSettleOrder,
    handleOpenSplitBill,
  ]);

  if (loading) {
    return (
      <div className="min-h-screen bg-[#FAF9F6] flex flex-col items-center justify-center text-heritage-espresso space-y-4 font-sans">
        <Loader2 className="w-12 h-12 text-heritage-gold animate-spin" />
        <p className="text-xs font-black uppercase tracking-widest text-heritage-espresso/50">Loading High-Velocity POS Engine...</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#FAF9F6] text-heritage-espresso flex flex-col font-sans select-none overflow-hidden antialiased">
      
      {/* TOP COMMAND BAR */}
      <header className="h-16 bg-white border-b border-heritage-espresso/10 px-6 flex items-center justify-between z-30 shadow-sm">
        
        {/* Brand & Shift Indicator */}
        <div className="flex items-center gap-6">
          <button
            onClick={() => navigate('/admin')}
            className="flex items-center gap-2 text-heritage-espresso/70 hover:text-heritage-espresso px-3.5 py-1.5 rounded-xl bg-heritage-stone/40 border border-heritage-espresso/10 transition-colors text-xs font-bold"
            title="Exit to Admin Suite"
          >
            <ArrowLeft size={14} />
            <span>Admin</span>
          </button>

          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-2xl bg-heritage-espresso flex items-center justify-center text-heritage-gold font-serif italic text-lg shadow-md">
              J
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-serif italic font-bold text-base text-heritage-espresso tracking-wide">Jaya Dhaba</span>
                <span className="px-2 py-0.5 rounded-full text-[9px] font-black uppercase tracking-widest bg-heritage-gold/10 text-heritage-gold border border-heritage-gold/20">
                  POS v2.0
                </span>
              </div>
              <span className="text-[9px] font-black uppercase tracking-widest text-heritage-espresso/30">Counter Fast-Billing</span>
            </div>
          </div>

          <div className="h-6 w-px bg-heritage-espresso/10" />

          {/* Shift Pill */}
          <button
            onClick={() => setShiftModalOpen(true)}
            className={`flex items-center gap-2.5 px-4 py-1.5 rounded-full border text-xs font-bold transition-all ${
              activeShift
                ? 'bg-emerald-50 border-emerald-300 text-emerald-800 hover:bg-emerald-100'
                : 'bg-amber-50 border-amber-300 text-amber-900 hover:bg-amber-100 animate-pulse'
            }`}
          >
            <span className={`w-2 h-2 rounded-full ${activeShift ? 'bg-emerald-500 animate-ping' : 'bg-amber-500'}`} />
            <span className="text-[10px] font-black uppercase tracking-widest">
              {activeShift ? `Shift Active (Float: ${formatRupee(activeShift.opening_cash)})` : 'Shift Closed • Tap to Open'}
            </span>
          </button>
        </div>

        {/* Hotkeys & Actions */}
        <div className="flex items-center gap-4">
          <div className="hidden lg:flex items-center gap-2 text-[10px] font-black uppercase tracking-widest text-heritage-espresso/50 bg-heritage-stone/30 px-4 py-1.5 rounded-xl border border-heritage-espresso/10">
            <span className="text-heritage-gold font-bold">[F2]</span> New
            <span className="text-heritage-espresso/20">•</span>
            <span className="text-heritage-gold font-bold">[F4]</span> Table
            <span className="text-heritage-espresso/20">•</span>
            <span className="text-heritage-gold font-bold">[/]</span> Search
            <span className="text-heritage-espresso/20">•</span>
            <span className="text-heritage-gold font-bold">[F7]</span> KOT
            <span className="text-heritage-espresso/20">•</span>
            <span className="text-heritage-gold font-bold">[F9]</span> Settle
            <span className="text-heritage-espresso/20">•</span>
            <span className="text-heritage-gold font-bold">[F10]</span> Print
          </div>

          <button
            onClick={handleOpenRecent}
            className="flex items-center gap-2 px-3.5 py-1.5 rounded-xl bg-white hover:bg-heritage-stone/40 border border-heritage-espresso/10 text-xs font-bold text-heritage-espresso transition-colors shadow-sm"
          >
            <History size={14} />
            <span>Recent Bills</span>
          </button>

          {/* Staff Identity & Quick Switch */}
          <div className="flex items-center gap-2">
            {activeStaff ? (
              <div className="flex items-center gap-2 bg-heritage-espresso/5 border border-heritage-espresso/15 px-3 py-1.5 rounded-xl text-xs">
                <div className="w-6 h-6 rounded-full bg-heritage-terracotta text-white flex items-center justify-center font-bold text-[10px] shadow-sm">
                  {activeStaff.name ? activeStaff.name.charAt(0).toUpperCase() : 'S'}
                </div>
                <div className="flex flex-col text-left">
                  <span className="font-bold text-heritage-espresso leading-tight text-[11px]">{activeStaff.name}</span>
                  <span className="text-[8px] font-black uppercase tracking-wider text-heritage-espresso/50">
                    {activeStaff.role_title || 'Staff'} • {activeStaff.employee_code}
                  </span>
                </div>
                <button
                  onClick={() => setPinPadOpen(true)}
                  className="ml-1.5 px-2 py-0.5 text-[9px] font-black uppercase tracking-wider bg-white border border-heritage-espresso/15 rounded-md hover:bg-heritage-stone/30 text-heritage-espresso transition-colors shadow-2xs"
                  title="Switch Active Staff (PIN)"
                >
                  Switch
                </button>
                <button
                  onClick={() => {
                    clearStaffSession();
                    toast('Staff signed out', 'info');
                  }}
                  className="p-1 text-heritage-espresso/40 hover:text-red-600 rounded-md transition-colors"
                  title="Sign Out Staff"
                >
                  <LogOut size={12} />
                </button>
              </div>
            ) : (
              <button
                onClick={() => setPinPadOpen(true)}
                className="flex items-center gap-1.5 bg-amber-500/10 border border-amber-500/30 text-amber-900 hover:bg-amber-500/20 px-3 py-1.5 rounded-xl text-xs font-bold transition-all shadow-2xs"
                title="Sign in with Staff PIN"
              >
                <KeyRound size={13} className="text-amber-700" />
                <span className="text-[10px] font-black uppercase tracking-wider">Staff PIN</span>
              </button>
            )}
          </div>

          {/* Offline Sync & Hardware Status Pill */}
          <button
            onClick={() => {
              loadOfflineOrdersList();
              setSyncDrawerOpen(true);
            }}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl border text-xs font-bold transition-all shadow-sm ${
              !syncState.isOnline
                ? 'bg-amber-500/15 border-amber-500/40 text-amber-900 animate-pulse'
                : syncState.stats.pendingOrders > 0
                ? 'bg-blue-50 border-blue-300 text-blue-800'
                : 'bg-emerald-50 border-emerald-300 text-emerald-800'
            }`}
            title="Terminal Sync & Hardware Spooler Status"
          >
            {!syncState.isOnline ? (
              <WifiOff size={13} className="text-amber-700" />
            ) : (
              <Wifi size={13} className="text-emerald-700" />
            )}
            <span className="text-[10px] font-black uppercase tracking-wider">
              {!syncState.isOnline
                ? `Offline (${syncState.stats.pendingOrders} queued)`
                : syncState.stats.pendingOrders > 0
                ? `Sync (${syncState.stats.pendingOrders})`
                : 'Online'}
            </span>
          </button>

          <div className="flex items-center gap-2 text-xs font-serif italic text-heritage-espresso bg-white px-3.5 py-1.5 rounded-xl border border-heritage-espresso/10 shadow-sm">
            <Clock size={14} className="text-heritage-gold" />
            <span>{currentTime.toLocaleTimeString('en-IN', { hour12: true })}</span>
          </div>
        </div>
      </header>

      {/* CHANNEL & TABLE BAR */}
      <section className="h-14 bg-heritage-stone/30 border-b border-heritage-espresso/10 px-6 flex items-center justify-between gap-4">
        {/* Order Channel Selector */}
        <div className="flex items-center gap-1.5 bg-white p-1 rounded-2xl border border-heritage-espresso/10 shadow-sm">
          {CHANNELS.map((ch) => {
            const Icon = ch.icon;
            const active = channel === ch.id;
            return (
              <button
                key={ch.id}
                onClick={() => setChannel(ch.id)}
                className={`flex items-center gap-2 px-4 py-1.5 rounded-xl text-[10px] font-black uppercase tracking-widest transition-all ${
                  active
                    ? 'bg-heritage-terracotta text-white shadow-md'
                    : 'text-heritage-espresso/60 hover:text-heritage-espresso hover:bg-heritage-stone/40'
                }`}
              >
                <Icon size={13} />
                <span>{ch.label}</span>
              </button>
            );
          })}
        </div>

        {/* Channel Details: Table Selector or Guest Info */}
        <div className="flex items-center gap-3">
          {channel === 'dine_in' ? (
            <div className="flex items-center gap-2">
              <button
                onClick={() => setTablePickerOpen(true)}
                className={`flex items-center gap-2.5 px-4 py-2 rounded-2xl border text-xs font-bold transition-all ${
                  selectedTable
                    ? 'bg-heritage-gold/10 border-heritage-gold/40 text-heritage-gold font-bold'
                    : 'bg-white border-heritage-espresso/10 text-heritage-espresso hover:bg-heritage-stone/40'
                }`}
              >
                <Utensils size={14} />
                <span>{selectedTable ? `Table: ${selectedTable.label} (${selectedTable.capacity}p)` : 'Select Table [F4]'}</span>
                <ChevronDown size={14} />
              </button>

              <button
                onClick={() => navigate('/admin/tables')}
                className="flex items-center gap-1.5 px-3.5 py-2 rounded-2xl border border-heritage-espresso/10 bg-white hover:bg-heritage-stone/40 text-xs font-bold text-heritage-espresso transition-colors"
                title="Open Visual Floor Map"
              >
                <Layers size={13} className="text-heritage-gold" />
                <span className="hidden sm:inline">Floor Map</span>
              </button>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <input
                type="text"
                value={customerName}
                onChange={(e) => setCustomerName(e.target.value)}
                placeholder="Customer Name..."
                className="bg-white border border-heritage-espresso/10 rounded-2xl px-3.5 py-2 text-xs text-heritage-espresso placeholder:text-heritage-espresso/30 outline-none focus:border-heritage-gold w-44 font-bold"
              />
              <input
                type="tel"
                value={customerPhone}
                onChange={(e) => setCustomerPhone(e.target.value)}
                placeholder="Phone (WhatsApp)..."
                className="bg-white border border-heritage-espresso/10 rounded-2xl px-3.5 py-2 text-xs text-heritage-espresso placeholder:text-heritage-espresso/30 outline-none focus:border-heritage-gold w-36 font-bold"
              />
            </div>
          )}

          {/* Waiter Pill */}
          <div className="flex items-center gap-2 bg-white border border-heritage-espresso/10 rounded-2xl px-3.5 py-2 text-xs">
            <User size={13} className="text-heritage-espresso/40" />
            <select
              value={waiterName}
              onChange={(e) => setWaiterName(e.target.value)}
              className="bg-transparent text-heritage-espresso text-xs font-bold focus:outline-none cursor-pointer"
            >
              <option value="Suresh" className="bg-white text-heritage-espresso">Suresh (Cap.)</option>
              <option value="Ramesh" className="bg-white text-heritage-espresso">Ramesh (Waiter)</option>
              <option value="Mahesh" className="bg-white text-heritage-espresso">Mahesh (Waiter)</option>
              <option value="Direct" className="bg-white text-heritage-espresso">Direct Counter</option>
            </select>
          </div>
        </div>
      </section>

      {/* MAIN TWO-PANE LAYOUT */}
      <main className="flex-1 flex overflow-hidden">
        
        {/* LEFT PANE: DISH CATALOG & SEARCH (60%) */}
        <section className="flex-1 flex flex-col border-r border-heritage-espresso/10 bg-[#FAF9F6] overflow-hidden">
          
          {/* SEARCH & FILTERS HEADER */}
          <div className="p-4 border-b border-heritage-espresso/10 flex items-center gap-4 bg-white shadow-sm">
            {/* Search Input */}
            <div className="flex-1 relative">
              <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 text-heritage-espresso/40" size={15} />
              <input
                ref={searchInputRef}
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search dish by name, category... (Press '/' to focus)"
                className="w-full bg-heritage-stone/20 border border-heritage-espresso/10 rounded-2xl pl-10 pr-10 py-2.5 text-xs font-bold text-heritage-espresso placeholder:text-heritage-espresso/30 focus:outline-none focus:border-heritage-gold focus:bg-white transition-all"
              />
              {searchQuery && (
                <button
                  onClick={() => setSearchQuery('')}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-heritage-espresso/40 hover:text-heritage-espresso"
                >
                  <X size={14} />
                </button>
              )}
            </div>

            {/* Dietary Toggle */}
            <div className="flex items-center gap-1 bg-heritage-stone/30 p-1 rounded-2xl border border-heritage-espresso/10">
              <button
                onClick={() => setDietaryFilter('all')}
                className={`px-3 py-1.5 rounded-xl text-[10px] font-black uppercase tracking-widest transition-colors ${
                  dietaryFilter === 'all' ? 'bg-heritage-espresso text-white font-bold shadow-sm' : 'text-heritage-espresso/60 hover:text-heritage-espresso'
                }`}
              >
                All
              </button>
              <button
                onClick={() => setDietaryFilter('veg')}
                className={`px-3 py-1.5 rounded-xl text-[10px] font-black uppercase tracking-widest transition-colors flex items-center gap-1.5 ${
                  dietaryFilter === 'veg' ? 'bg-emerald-50 text-emerald-800 border border-emerald-300 font-bold shadow-sm' : 'text-heritage-espresso/60 hover:text-heritage-espresso'
                }`}
              >
                <span className="w-2 h-2 rounded-full bg-emerald-500" />
                Veg
              </button>
              <button
                onClick={() => setDietaryFilter('non-veg')}
                className={`px-3 py-1.5 rounded-xl text-[10px] font-black uppercase tracking-widest transition-colors flex items-center gap-1.5 ${
                  dietaryFilter === 'non-veg' ? 'bg-rose-50 text-rose-800 border border-rose-300 font-bold shadow-sm' : 'text-heritage-espresso/60 hover:text-heritage-espresso'
                }`}
              >
                <span className="w-2 h-2 rounded-full bg-rose-500" />
                Non-Veg
              </button>
            </div>
          </div>

          {/* CATEGORY BAR */}
          <div className="flex items-center gap-2 p-3 overflow-x-auto border-b border-heritage-espresso/10 no-scrollbar bg-white/70">
            <button
              onClick={() => setSelectedCategory('all')}
              className={`px-4 py-2 rounded-2xl text-[10px] font-black uppercase tracking-widest whitespace-nowrap transition-all ${
                selectedCategory === 'all'
                  ? 'bg-heritage-espresso text-white shadow-md'
                  : 'bg-heritage-stone/40 text-heritage-espresso/60 hover:bg-white hover:text-heritage-espresso border border-heritage-espresso/5'
              }`}
            >
              All Items ({menuItems.length})
            </button>
            {categories.map((cat) => (
              <button
                key={cat.id}
                onClick={() => setSelectedCategory(cat.id)}
                className={`px-4 py-2 rounded-2xl text-[10px] font-black uppercase tracking-widest whitespace-nowrap transition-all ${
                  selectedCategory === cat.id
                    ? 'bg-heritage-gold text-white shadow-md'
                    : 'bg-heritage-stone/40 text-heritage-espresso/60 hover:bg-white hover:text-heritage-espresso border border-heritage-espresso/5'
                }`}
              >
                {cat.name}
              </button>
            ))}
          </div>

          {/* DISH GRID */}
          <div className="flex-1 overflow-y-auto p-4 grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-4 auto-rows-max">
            {filteredItems.map((item) => {
              const totalCount = cartItems
                .filter((x) => x.menu_item_id === item.id)
                .reduce((sum, x) => sum + x.qty, 0);

              return (
                <div
                  key={item.id}
                  className={`relative flex flex-col justify-between p-4 rounded-[2rem] border transition-all duration-300 ${
                    totalCount > 0
                      ? 'bg-amber-50/60 border-heritage-gold shadow-lg ring-2 ring-heritage-gold/30'
                      : 'bg-white hover:bg-heritage-stone/20 border-heritage-espresso/10 hover:border-heritage-gold/50 shadow-[0_10px_30px_rgba(74,55,40,0.03)]'
                  }`}
                >
                  {/* Badge & Dietary */}
                  <div className="flex items-start justify-between gap-2 mb-2">
                    <div className="flex items-center gap-1.5">
                      <span className={`w-2.5 h-2.5 rounded-sm border ${item.is_veg ? 'border-emerald-500 bg-emerald-500/20' : 'border-red-500 bg-red-500/20'} flex items-center justify-center`}>
                        <span className={`w-1 h-1 rounded-full ${item.is_veg ? 'bg-emerald-500' : 'bg-red-500'}`} />
                      </span>
                      <span className="text-[9px] font-black uppercase tracking-widest text-heritage-espresso/40 truncate max-w-[100px]">
                        {item.category_name}
                      </span>
                    </div>

                    {totalCount > 0 && (
                      <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase bg-heritage-gold text-white shadow-sm">
                        {totalCount}x
                      </span>
                    )}
                  </div>

                  {/* Dish Name */}
                  <div className="mb-3">
                    <h4 className="font-serif italic font-bold text-sm text-heritage-espresso line-clamp-2 leading-snug">
                      {item.name}
                    </h4>
                  </div>

                  {/* Portion & Add Buttons */}
                  <div className="mt-auto pt-3 border-t border-heritage-espresso/10">
                    {item.has_modifiers ? (
                      <button
                        onClick={() => handleOpenItemConfig(item)}
                        className="w-full flex items-center justify-between py-2 px-3 rounded-2xl bg-amber-50 hover:bg-heritage-gold hover:text-white border border-heritage-gold/40 transition-all group"
                      >
                        <div className="flex flex-col text-left">
                          <span className="text-[8px] font-black uppercase tracking-widest text-heritage-gold group-hover:text-white">CUSTOMIZE</span>
                          <span className="text-xs font-serif italic font-bold">
                            {formatRupee(item.portions?.[0]?.price || item.price_full || item.price)}
                          </span>
                        </div>
                        <span className="text-[9px] font-black uppercase tracking-widest bg-heritage-gold/20 group-hover:bg-white/20 text-heritage-espresso group-hover:text-white px-2 py-0.5 rounded-full font-bold">
                          SELECT &gt;
                        </span>
                      </button>
                    ) : item.portions && item.portions.length > 0 ? (
                      <div className="flex items-center gap-1.5 flex-wrap w-full">
                        {item.portions.map((p) => (
                          <button
                            key={p.id}
                            onClick={() => handleDirectAddItem(item, p)}
                            className="flex-1 flex flex-col items-center justify-center py-1.5 px-2 rounded-2xl bg-heritage-stone/30 hover:bg-heritage-terracotta hover:text-white border border-heritage-espresso/5 transition-all group min-w-[55px]"
                          >
                            <span className="text-[8px] font-black uppercase tracking-widest text-heritage-espresso/50 group-hover:text-white">{p.name}</span>
                            <span className="text-xs font-serif italic font-bold">{formatRupee(p.price)}</span>
                          </button>
                        ))}
                      </div>
                    ) : item.has_half ? (
                      <div className="flex items-center gap-2">
                        {/* Half Button */}
                        <button
                          onClick={() => handleDirectAddItem(item, { name: 'half', price: item.price_half })}
                          className="flex-1 flex flex-col items-center justify-center py-2 px-2 rounded-2xl bg-heritage-stone/30 hover:bg-heritage-terracotta hover:text-white border border-heritage-espresso/5 transition-all group"
                        >
                          <span className="text-[8px] font-black uppercase tracking-widest text-heritage-espresso/50 group-hover:text-white">HALF</span>
                          <span className="text-xs font-serif italic font-bold">{formatRupee(item.price_half)}</span>
                        </button>
                        {/* Full Button */}
                        <button
                          onClick={() => handleDirectAddItem(item, { name: 'full', price: item.price_full || item.price })}
                          className="flex-1 flex flex-col items-center justify-center py-2 px-2 rounded-2xl bg-heritage-stone/30 hover:bg-heritage-terracotta hover:text-white border border-heritage-espresso/5 transition-all group"
                        >
                          <span className="text-[8px] font-black uppercase tracking-widest text-heritage-espresso/50 group-hover:text-white">FULL</span>
                          <span className="text-xs font-serif italic font-bold">{formatRupee(item.price_full)}</span>
                        </button>
                      </div>
                    ) : (
                      <button
                        onClick={() => handleDirectAddItem(item, { name: 'full', price: item.price_full || item.price })}
                        className="w-full flex items-center justify-between py-2.5 px-3.5 rounded-2xl bg-heritage-stone/30 hover:bg-heritage-terracotta hover:text-white border border-heritage-espresso/5 transition-all group"
                      >
                        <span className="text-xs font-serif italic font-bold text-heritage-espresso group-hover:text-white">{formatRupee(item.price_full || item.price)}</span>
                        <span className="text-[9px] font-black uppercase tracking-widest bg-heritage-espresso/5 group-hover:bg-white/20 px-2 py-0.5 rounded-full">
                          + ADD
                        </span>
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* RIGHT PANE: ACTIVE TICKET / BILL SLIP (40%) */}
        <section className="w-[420px] xl:w-[480px] bg-white flex flex-col border-l border-heritage-espresso/10 overflow-hidden shadow-sm">
          
          {/* TICKET HEADER */}
          <div className="p-4 border-b border-heritage-espresso/10 bg-heritage-stone/20 flex items-center justify-between">
            <div>
              <div className="flex items-center gap-2">
                <Receipt className="text-heritage-gold" size={16} />
                <span className="font-serif italic font-bold text-sm text-heritage-espresso">Current Ticket</span>
              </div>
              <p className="text-[10px] font-black uppercase tracking-widest text-heritage-espresso/40 mt-0.5">
                {channel === 'dine_in' ? (selectedTable ? `Table: ${selectedTable.label}` : 'Dine-In (No Table)') : `${channel.toUpperCase()} Order`}
              </p>
            </div>

            {cartItems.length > 0 && (
              <button
                onClick={clearTicket}
                className="text-[10px] font-black uppercase tracking-widest text-rose-600 hover:text-rose-700 px-3 py-1.5 rounded-xl bg-rose-50 border border-rose-200 transition-colors flex items-center gap-1 shadow-sm"
                title="Clear Ticket [F2]"
              >
                <Trash2 size={12} />
                <span>Clear [F2]</span>
              </button>
            )}
          </div>

          {/* RECOVERED DRAFT BANNER */}
          {recoveredDraft && (
            <div className="mx-4 mt-3 p-3 bg-amber-50 border border-amber-200 rounded-2xl flex flex-col gap-2 shadow-sm">
              <div className="flex items-start gap-2">
                <Sparkles className="text-amber-700 shrink-0 mt-0.5" size={16} />
                <div className="text-xs text-amber-900 leading-tight">
                  <span className="font-bold">Recovered unsent ticket</span> ({recoveredDraft.cartItems?.length || 0} items) from this terminal.
                  <div className="text-[10px] text-amber-800/80 mt-0.5">Review items before sending to kitchen.</div>
                </div>
              </div>
              <div className="flex items-center gap-2 mt-1">
                <button
                  onClick={handleRestoreDraft}
                  className="flex-1 py-1.5 px-3 rounded-xl bg-heritage-gold hover:bg-heritage-gold/90 text-white font-bold text-xs shadow-sm transition-all"
                >
                  Restore Draft
                </button>
                <button
                  onClick={handleDiscardDraft}
                  className="py-1.5 px-3 rounded-xl bg-white border border-amber-300 text-amber-900 font-bold text-xs hover:bg-amber-100 transition-all"
                >
                  Discard
                </button>
              </div>
            </div>
          )}

          {/* SMART PAIRING SUGGESTIONS */}
          {cartItems.length > 0 && smartSuggestions.length > 0 && (
            <div className="px-4 py-2.5 bg-heritage-stone/30 border-b border-heritage-espresso/10">
              <div className="flex items-center gap-1.5 text-[9px] font-black uppercase tracking-widest text-heritage-espresso/50 mb-1.5">
                <Sparkles size={11} className="text-heritage-gold" />
                <span>Frequently Paired Add-ons</span>
              </div>
              <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar pb-0.5">
                {smartSuggestions.map((sug) => (
                  <button
                    key={sug.id}
                    onClick={() => handleAddItem(sug, 'full')}
                    className="shrink-0 px-2.5 py-1 rounded-xl bg-white hover:bg-heritage-terracotta hover:text-white border border-heritage-espresso/10 text-[10px] font-bold text-heritage-espresso transition-all shadow-sm flex items-center gap-1 group"
                  >
                    <Plus size={10} className="text-heritage-gold group-hover:text-white" />
                    <span>{sug.name}</span>
                    <span className="opacity-60">₹{sug.price_full || sug.price}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* LINE ITEMS LIST */}
          <div className="flex-1 overflow-y-auto p-4 space-y-2.5 bg-[#FAF9F6]/50">
            {cartItems.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center p-6 text-heritage-espresso/40 space-y-3">
                <div className="w-16 h-16 rounded-full bg-heritage-stone/40 border border-heritage-espresso/10 flex items-center justify-center text-heritage-espresso/30">
                  <Utensils size={24} />
                </div>
                <div>
                  <p className="text-xs font-serif italic font-bold text-heritage-espresso/60">Cart is Empty</p>
                  <p className="text-[10px] text-heritage-espresso/40 mt-1">Tap dishes on the catalog or press '/' to search and add</p>
                </div>
              </div>
            ) : (
              cartItems.map((item) => (
                <div
                  key={item.id}
                  className="bg-white p-3.5 rounded-2xl border border-heritage-espresso/10 hover:border-heritage-gold/40 transition-all flex flex-col gap-2 shadow-[0_4px_15px_rgba(74,55,40,0.02)]"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-serif italic font-bold text-sm text-heritage-espresso leading-tight">{item.name}</span>
                        <span className="px-2 py-0.5 rounded-full text-[9px] font-black uppercase tracking-widest bg-heritage-stone/40 text-heritage-espresso/70 border border-heritage-espresso/5">
                          {item.portion}
                        </span>
                      </div>
                      {item.modifiers && item.modifiers.length > 0 && (
                        <div className="flex flex-wrap gap-1 mt-1">
                          {item.modifiers.map((m, idx) => (
                            <span
                              key={idx}
                              className="inline-flex items-center px-1.5 py-0.5 rounded-md text-[9px] font-bold bg-amber-50 text-amber-900 border border-amber-200/60"
                            >
                              + {m.name} {m.price > 0 ? `(+₹${m.price})` : ''}
                            </span>
                          ))}
                        </div>
                      )}
                      <p className="text-xs text-heritage-espresso/60 font-bold mt-1">
                        {formatRupee(item.unit_price)} × {item.qty} = <span className="font-black text-heritage-espresso">{formatRupee(item.unit_price * item.qty)}</span>
                      </p>
                    </div>

                    {/* Quantity Stepper */}
                    <div className="flex items-center gap-1 bg-heritage-stone/30 rounded-xl p-1 border border-heritage-espresso/10">
                      <button
                        onClick={() => handleUpdateQty(item.id, -1)}
                        className="w-6 h-6 rounded-lg flex items-center justify-center text-heritage-espresso/70 hover:text-heritage-espresso hover:bg-white font-bold transition-colors"
                      >
                        -
                      </button>
                      <span className="w-6 text-center text-xs font-bold text-heritage-espresso">{item.qty}</span>
                      <button
                        onClick={() => handleUpdateQty(item.id, 1)}
                        className="w-6 h-6 rounded-lg flex items-center justify-center text-heritage-espresso/70 hover:text-heritage-espresso hover:bg-white font-bold transition-colors"
                      >
                        +
                      </button>
                    </div>

                    <button
                      onClick={() => handleRemoveItem(item.id)}
                      className="text-heritage-espresso/30 hover:text-rose-600 p-1 rounded-lg transition-colors"
                    >
                      <X size={14} />
                    </button>
                  </div>

                  {/* Special Note Button / Text */}
                  <div className="flex items-center justify-between text-[10px] font-bold pt-2 border-t border-heritage-espresso/5">
                    {item.note ? (
                      <span className="text-heritage-gold italic truncate max-w-[240px]">Note: "{item.note}"</span>
                    ) : (
                      <span className="text-heritage-espresso/30">No special instructions</span>
                    )}
                    <button
                      onClick={() => {
                        setLineNoteModalItem(item);
                        setTempNoteText(item.note || '');
                      }}
                      className="text-heritage-espresso/50 hover:text-heritage-espresso underline cursor-pointer"
                    >
                      {item.note ? 'Edit Note' : '+ Add Note'}
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>

          {/* FINANCIAL SUMMARY */}
          <div className="p-4 bg-heritage-stone/20 border-t border-heritage-espresso/10 space-y-2 text-xs">
            <div className="flex justify-between text-heritage-espresso/60 font-bold">
              <span>Subtotal:</span>
              <span className="text-heritage-espresso">{formatRupee(calculations.subtotal)}</span>
            </div>

            {/* Discount Row */}
            <div className="flex justify-between items-center text-heritage-espresso/60 font-bold">
              <button
                onClick={() => setDiscountModalOpen(true)}
                className="text-heritage-gold hover:underline flex items-center gap-1 font-bold"
              >
                <Percent size={11} />
                <span>{calculations.discountAmount > 0 ? `Discount (${discountReason || 'Manual'}):` : '+ Apply Discount'}</span>
              </button>
              <span className={calculations.discountAmount > 0 ? 'text-emerald-700 font-bold' : ''}>
                {calculations.discountAmount > 0 ? `-${formatRupee(calculations.discountAmount)}` : '₹0'}
              </span>
            </div>

            {/* Parcel Charge Toggle */}
            <div className="flex justify-between items-center text-heritage-espresso/60 font-bold">
              <label className="flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={parcelChargeEnabled}
                  onChange={(e) => setParcelChargeEnabled(e.target.checked)}
                  className="rounded border-heritage-espresso/20 text-heritage-gold focus:ring-0 cursor-pointer"
                />
                <span>Packaging / Parcel:</span>
              </label>
              <span className="text-heritage-espresso">{formatRupee(calculations.parcelCharge)}</span>
            </div>

            {/* GST */}
            <div className="flex justify-between text-heritage-espresso/60 font-bold">
              <span>GST (CGST + SGST 5%):</span>
              <span className="text-heritage-espresso">{formatRupee(calculations.tax)}</span>
            </div>

            {calculations.roundOff !== 0 && (
              <div className="flex justify-between text-heritage-espresso/50 text-[10px] font-bold">
                <span>Round Off:</span>
                <span>{calculations.roundOff > 0 ? `+${calculations.roundOff.toFixed(2)}` : calculations.roundOff.toFixed(2)}</span>
              </div>
            )}

            {/* Grand Total */}
            <div className="pt-3 border-t border-heritage-espresso/15 flex justify-between items-baseline">
              <span className="font-serif italic font-bold text-base text-heritage-espresso">Grand Total:</span>
              <span className="font-serif italic font-black text-2xl text-heritage-terracotta tracking-tight">
                {formatRupee(calculations.grandTotal)}
              </span>
            </div>
          </div>

          {/* TENDER & PAYMENT SELECTOR */}
          <div className="p-4 bg-white border-t border-heritage-espresso/10 space-y-3">
            {/* Payment Mode Buttons */}
            <div className="grid grid-cols-5 gap-1 bg-heritage-stone/30 p-1 rounded-2xl border border-heritage-espresso/10">
              {[
                { id: 'cash', label: 'Cash' },
                { id: 'upi', label: 'UPI QR' },
                { id: 'card', label: 'Card' },
                { id: 'multi', label: 'Multi' },
                { id: 'unpaid', label: 'Pay Later' },
              ].map((m) => (
                <button
                  key={m.id}
                  onClick={() => {
                    setPaymentMethod(m.id);
                    if (m.id === 'multi') {
                      setMultiTenderTargetOrder({
                        id: selectedTable?.active_order?.order_id || 'active',
                        order_number: selectedTable?.active_order?.order_number || 'TICKET',
                        total: calculations.grandTotal,
                      });
                      setMultiTenderTargetSplit(null);
                      setMultiTenderOpen(true);
                    }
                  }}
                  className={`py-2 rounded-xl text-[11px] font-bold transition-all ${
                    paymentMethod === m.id
                      ? 'bg-heritage-espresso text-white shadow-md'
                      : 'text-heritage-espresso/60 hover:text-heritage-espresso hover:bg-white'
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>

            {/* Cash Calculator */}
            {paymentMethod === 'cash' && (
              <div className="space-y-2 bg-heritage-stone/20 p-3 rounded-2xl border border-heritage-espresso/10">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-heritage-espresso/70">Cash Given:</span>
                  <input
                    type="number"
                    value={cashTendered}
                    onChange={(e) => setCashTendered(e.target.value)}
                    placeholder={String(calculations.grandTotal)}
                    className="flex-1 bg-white border border-heritage-espresso/10 rounded-xl px-3 py-1.5 text-xs font-bold text-heritage-espresso text-right focus:outline-none focus:border-heritage-gold shadow-sm"
                  />
                </div>

                {/* Denomination Chips */}
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={() => setCashTendered(String(calculations.grandTotal))}
                    className="flex-1 py-1 rounded-xl bg-white hover:bg-heritage-stone/40 border border-heritage-espresso/10 text-[10px] font-bold text-heritage-espresso shadow-sm transition-all"
                  >
                    Exact
                  </button>
                  {CASH_DENOMINATIONS.map((amt) => (
                    <button
                      key={amt}
                      onClick={() => setCashTendered(String(amt))}
                      className="flex-1 py-1 rounded-xl bg-white hover:bg-heritage-stone/40 border border-heritage-espresso/10 text-[10px] font-bold text-heritage-espresso shadow-sm transition-all"
                    >
                      ₹{amt}
                    </button>
                  ))}
                </div>

                {tenderCalculations.tendered >= calculations.grandTotal && (
                  <div className="flex justify-between items-center pt-2 border-t border-heritage-espresso/10 text-xs font-bold text-emerald-800">
                    <span>Return Change:</span>
                    <span>{formatRupee(tenderCalculations.change)}</span>
                  </div>
                )}
              </div>
            )}

            {/* Multi-Tender Callout */}
            {paymentMethod === 'multi' && (
              <div className="bg-heritage-stone/20 p-3 rounded-2xl border border-heritage-espresso/10 text-center space-y-2">
                <p className="text-xs text-heritage-espresso/70 font-medium">
                  Multi-tender payment active. Combine Cash, UPI, and Cards with live change calculation.
                </p>
                <button
                  type="button"
                  onClick={() => {
                    setMultiTenderTargetOrder({
                      id: selectedTable?.active_order?.order_id || 'active',
                      order_number: selectedTable?.active_order?.order_number || 'TICKET',
                      total: calculations.grandTotal,
                    });
                    setMultiTenderTargetSplit(null);
                    setMultiTenderOpen(true);
                  }}
                  className="w-full py-2.5 rounded-xl bg-heritage-espresso text-white text-xs font-bold flex items-center justify-center gap-2 shadow-sm hover:bg-heritage-espresso/90"
                >
                  <CreditCard size={14} />
                  <span>Configure Multi-Tender Payments</span>
                </button>
              </div>
            )}

            {/* ACTION TRIGGERS */}
            <div className="space-y-2">
              <div className="grid grid-cols-2 gap-2">
                <button
                  disabled={isSubmittingOrder || cartItems.length === 0}
                  onClick={handleSendKotOnly}
                  className="py-2.5 px-3 rounded-2xl bg-amber-50 hover:bg-amber-100 text-amber-900 font-black text-xs uppercase tracking-wider flex items-center justify-center gap-1.5 border border-amber-300 transition-all disabled:opacity-50 shadow-sm"
                >
                  <Flame size={14} className="text-amber-600" />
                  <span>Fire KOT {selectedTable?.active_order ? '(Add-On)' : '[F7]'}</span>
                </button>

                <button
                  disabled={isSubmittingOrder || (cartItems.length === 0 && !selectedTable?.active_order)}
                  onClick={handleOpenSplitBill}
                  className="py-2.5 px-3 rounded-2xl bg-white hover:bg-heritage-stone/30 text-heritage-espresso font-black text-xs uppercase tracking-wider flex items-center justify-center gap-1.5 border border-heritage-espresso/15 shadow-sm transition-all disabled:opacity-50"
                >
                  <Scissors size={14} className="text-heritage-terracotta" />
                  <span>Split Bill [F8]</span>
                </button>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <button
                  disabled={isSubmittingOrder || cartItems.length === 0}
                  onClick={() => {
                    if (paymentMethod === 'multi') {
                      setMultiTenderTargetOrder({
                        id: selectedTable?.active_order?.order_id || 'active',
                        order_number: selectedTable?.active_order?.order_number || 'TICKET',
                        total: calculations.grandTotal,
                      });
                      setMultiTenderTargetSplit(null);
                      setMultiTenderOpen(true);
                    } else {
                      handleSettleOrder({ autoPrint: false });
                    }
                  }}
                  className="py-3 px-4 rounded-2xl bg-heritage-espresso hover:bg-heritage-espresso/90 text-white font-black text-xs uppercase tracking-wider flex items-center justify-center gap-2 transition-colors disabled:opacity-50 shadow-md"
                >
                  <Check size={14} />
                  <span>Settle [F9]</span>
                </button>

                <button
                  disabled={isSubmittingOrder || cartItems.length === 0}
                  onClick={() => handleSettleOrder({ autoPrint: true })}
                  className="py-3 px-4 rounded-2xl bg-heritage-terracotta hover:bg-heritage-terracotta/90 text-white font-black text-xs uppercase tracking-wider flex items-center justify-center gap-2 shadow-lg shadow-heritage-terracotta/20 transition-all disabled:opacity-50"
                >
                  <Printer size={14} />
                  <span>Settle & Print [F10]</span>
                </button>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* TABLE PICKER MODAL */}
      {tablePickerOpen && (
        <div className="fixed inset-0 z-50 bg-heritage-espresso/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white border border-heritage-espresso/10 rounded-[2.5rem] w-full max-w-2xl overflow-hidden shadow-2xl flex flex-col">
            <div className="p-6 border-b border-heritage-espresso/10 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Utensils size={18} className="text-heritage-gold" />
                <h3 className="font-serif italic font-bold text-lg text-heritage-espresso">Select Dine-In Table</h3>
              </div>
              <button onClick={() => setTablePickerOpen(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>

            <div className="p-6 grid grid-cols-3 sm:grid-cols-4 md:grid-cols-5 gap-3 max-h-[480px] overflow-y-auto">
              {tables.map((t) => (
                <button
                  key={t.id}
                  onClick={() => {
                    setSelectedTable(t);
                    setTablePickerOpen(false);
                    toast(`Selected Table ${t.label}`, 'info');
                  }}
                  className={`p-4 rounded-2xl border flex flex-col items-center justify-center gap-2 transition-all ${
                    t.is_occupied
                      ? 'bg-rose-50 border-rose-200 text-rose-900 hover:bg-rose-100'
                      : 'bg-emerald-50 border-emerald-200 text-emerald-900 hover:bg-emerald-100'
                  } ${selectedTable?.id === t.id ? 'ring-2 ring-heritage-gold shadow-md' : ''}`}
                >
                  <span className="font-serif italic font-black text-xl text-heritage-espresso">{t.label}</span>
                  <span className="text-[10px] font-black uppercase tracking-widest text-heritage-espresso/50">{t.capacity} Seats</span>
                  <span className={`px-2 py-0.5 rounded-full text-[9px] font-black uppercase tracking-widest ${
                    t.is_occupied ? 'bg-rose-200 text-rose-900' : 'bg-emerald-200 text-emerald-900'
                  }`}>
                    {t.is_occupied ? 'Busy' : 'Free'}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* SHIFT REGISTER MODAL */}
      {shiftModalOpen && (
        <div className="fixed inset-0 z-50 bg-heritage-espresso/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white border border-heritage-espresso/10 rounded-[2.5rem] w-full max-w-md overflow-hidden shadow-2xl p-6 space-y-6">
            <div className="flex items-center justify-between border-b border-heritage-espresso/10 pb-4">
              <div className="flex items-center gap-2.5">
                <Coins size={20} className="text-heritage-gold" />
                <h3 className="font-serif italic font-bold text-lg text-heritage-espresso">Cash Register / Shift</h3>
              </div>
              <button onClick={() => setShiftModalOpen(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>

            {activeShift ? (
              /* CLOSE SHIFT FORM */
              <div className="space-y-4 text-xs font-bold text-heritage-espresso">
                <div className="bg-heritage-stone/20 p-4 rounded-2xl space-y-2 border border-heritage-espresso/10">
                  <div className="flex justify-between text-heritage-espresso/60">
                    <span>Shift Opened:</span>
                    <span className="text-heritage-espresso">{new Date(activeShift.opened_at).toLocaleTimeString('en-IN')}</span>
                  </div>
                  <div className="flex justify-between text-heritage-espresso/60">
                    <span>Opening Cash Float:</span>
                    <span className="text-heritage-espresso font-bold">{formatRupee(activeShift.opening_cash)}</span>
                  </div>
                  <div className="flex justify-between text-heritage-espresso/60">
                    <span>Cash Sales Today:</span>
                    <span className="text-emerald-700 font-bold">{formatRupee(activeShift.total_sales_cash)}</span>
                  </div>
                  <div className="flex justify-between text-heritage-espresso/60">
                    <span>Online Sales (UPI/Card):</span>
                    <span className="text-blue-700 font-bold">{formatRupee(activeShift.total_sales_online)}</span>
                  </div>
                  <div className="flex justify-between text-heritage-espresso pt-2 border-t border-heritage-espresso/10 font-black">
                    <span>Expected Cash in Drawer:</span>
                    <span className="text-heritage-terracotta text-sm">{formatRupee(activeShift.expected_cash_now)}</span>
                  </div>
                </div>

                <div>
                  <label className="block text-heritage-espresso/60 mb-1">Counted Physical Cash in Drawer (₹):</label>
                  <input
                    type="number"
                    value={closingCashInput}
                    onChange={(e) => setClosingCashInput(e.target.value)}
                    placeholder="Enter physical cash counted..."
                    className="w-full bg-heritage-stone/20 border border-heritage-espresso/10 rounded-2xl px-4 py-2.5 text-sm text-heritage-espresso font-bold focus:outline-none focus:border-heritage-gold"
                  />
                </div>

                {closingCashInput && (
                  <div className="p-3 rounded-2xl bg-heritage-stone/30 border border-heritage-espresso/10 flex justify-between font-bold">
                    <span>Variance (Excess / Shortage):</span>
                    <span className={Number(closingCashInput) - activeShift.expected_cash_now >= 0 ? 'text-emerald-700' : 'text-rose-700'}>
                      {formatRupee(Number(closingCashInput) - activeShift.expected_cash_now)}
                    </span>
                  </div>
                )}

                <button
                  disabled={shiftSubmitting || !closingCashInput}
                  onClick={handleCloseShift}
                  className="w-full py-3 rounded-2xl bg-rose-600 hover:bg-rose-700 text-white font-black uppercase tracking-wider text-xs transition-colors disabled:opacity-50 shadow-md"
                >
                  {shiftSubmitting ? 'Closing Shift...' : 'Reconcile & Close Shift'}
                </button>
              </div>
            ) : (
              /* OPEN SHIFT FORM */
              <div className="space-y-4 text-xs text-heritage-espresso">
                <p className="text-heritage-espresso/60">
                  Open a new cashier shift to begin counter billing. Enter starting petty cash / float.
                </p>

                <div>
                  <label className="block text-heritage-espresso/60 font-bold mb-1">Starting Cash Float (₹):</label>
                  <input
                    type="number"
                    value={openingCashInput}
                    onChange={(e) => setOpeningCashInput(e.target.value)}
                    className="w-full bg-heritage-stone/20 border border-heritage-espresso/10 rounded-2xl px-4 py-2.5 text-sm text-heritage-espresso font-bold focus:outline-none focus:border-heritage-gold"
                  />
                </div>

                <div>
                  <label className="block text-heritage-espresso/60 font-bold mb-1">Shift Notes (Optional):</label>
                  <input
                    type="text"
                    value={shiftNotesInput}
                    onChange={(e) => setShiftNotesInput(e.target.value)}
                    placeholder="e.g. Lunch peak shift"
                    className="w-full bg-heritage-stone/20 border border-heritage-espresso/10 rounded-2xl px-4 py-2.5 text-xs text-heritage-espresso focus:outline-none focus:border-heritage-gold"
                  />
                </div>

                <button
                  disabled={shiftSubmitting}
                  onClick={handleOpenShift}
                  className="w-full py-3 rounded-2xl bg-heritage-gold hover:bg-heritage-gold/90 text-white font-black uppercase tracking-wider text-xs transition-colors disabled:opacity-50 shadow-md"
                >
                  {shiftSubmitting ? 'Opening...' : 'Start Cashier Shift'}
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {/* DISCOUNT MODAL */}
      {discountModalOpen && (
        <div className="fixed inset-0 z-50 bg-heritage-espresso/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white border border-heritage-espresso/10 rounded-[2.5rem] w-full max-w-sm p-6 space-y-4 shadow-2xl text-xs text-heritage-espresso">
            <div className="flex justify-between items-center border-b border-heritage-espresso/10 pb-3">
              <h3 className="font-serif italic font-bold text-base text-heritage-espresso flex items-center gap-2">
                <Percent size={15} className="text-heritage-gold" />
                <span>Apply Bill Discount</span>
              </h3>
              <button onClick={() => setDiscountModalOpen(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={16} />
              </button>
            </div>

            <div className="flex rounded-2xl bg-heritage-stone/30 p-1 border border-heritage-espresso/10">
              <button
                onClick={() => setDiscountType('fixed')}
                className={`flex-1 py-1.5 rounded-xl text-center font-bold transition-all ${discountType === 'fixed' ? 'bg-heritage-espresso text-white shadow-sm' : 'text-heritage-espresso/60'}`}
              >
                Flat Rupee (₹)
              </button>
              <button
                onClick={() => setDiscountType('percent')}
                className={`flex-1 py-1.5 rounded-xl text-center font-bold transition-all ${discountType === 'percent' ? 'bg-heritage-espresso text-white shadow-sm' : 'text-heritage-espresso/60'}`}
              >
                Percentage (%)
              </button>
            </div>

            <div>
              <label className="block text-heritage-espresso/60 font-bold mb-1">Discount Value:</label>
              <input
                type="number"
                value={discountValue || ''}
                onChange={(e) => setDiscountValue(Number(e.target.value) || 0)}
                placeholder="e.g. 50 or 10"
                className="w-full bg-heritage-stone/20 border border-heritage-espresso/10 rounded-2xl px-4 py-2.5 text-sm text-heritage-espresso font-bold focus:outline-none focus:border-heritage-gold"
              />
            </div>

            <div>
              <label className="block text-heritage-espresso/60 font-bold mb-1">Reason / Authorization:</label>
              <select
                value={discountReason}
                onChange={(e) => setDiscountReason(e.target.value)}
                className="w-full bg-heritage-stone/20 border border-heritage-espresso/10 rounded-2xl px-4 py-2.5 text-xs text-heritage-espresso font-bold focus:outline-none cursor-pointer"
              >
                <option value="Cashier Discretion">Cashier Discretion</option>
                <option value="Manager Special">Manager Special</option>
                <option value="Regular Customer">Regular Customer</option>
                <option value="Food Quality Issue">Food Quality Issue</option>
                <option value="Owner Friends & Family">Owner Friends & Family</option>
              </select>
            </div>

            <div className="flex gap-2 pt-2">
              <button
                onClick={() => {
                  setDiscountValue(0);
                  setDiscountReason('');
                  setDiscountModalOpen(false);
                }}
                className="flex-1 py-2.5 rounded-2xl bg-heritage-stone/40 hover:bg-heritage-stone/60 text-heritage-espresso font-bold"
              >
                Remove
              </button>
              <button
                onClick={() => setDiscountModalOpen(false)}
                className="flex-1 py-2.5 rounded-2xl bg-heritage-gold text-white font-bold shadow-md"
              >
                Apply
              </button>
            </div>
          </div>
        </div>
      )}

      {/* LINE ITEM NOTE MODAL */}
      {lineNoteModalItem && (
        <div className="fixed inset-0 z-50 bg-heritage-espresso/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white border border-heritage-espresso/10 rounded-[2.5rem] w-full max-w-sm p-6 space-y-4 shadow-2xl text-xs text-heritage-espresso">
            <h3 className="font-serif italic font-bold text-base text-heritage-espresso">Special Kitchen Note for {lineNoteModalItem.name}</h3>
            <textarea
              value={tempNoteText}
              onChange={(e) => setTempNoteText(e.target.value)}
              placeholder="e.g. Less spicy, Extra gravy, No onions..."
              rows={3}
              className="w-full bg-heritage-stone/20 border border-heritage-espresso/10 rounded-2xl p-3 text-xs text-heritage-espresso focus:outline-none focus:border-heritage-gold"
            />
            <div className="flex gap-2">
              <button
                onClick={() => setLineNoteModalItem(null)}
                className="flex-1 py-2.5 rounded-2xl bg-heritage-stone/40 hover:bg-heritage-stone/60 text-heritage-espresso font-bold"
              >
                Cancel
              </button>
              <button
                onClick={() => {
                  setCartItems((prev) => prev.map((x) => x.id === lineNoteModalItem.id ? { ...x, note: tempNoteText } : x));
                  setLineNoteModalItem(null);
                }}
                className="flex-1 py-2.5 rounded-2xl bg-heritage-gold text-white font-bold shadow-md"
              >
                Save Note
              </button>
            </div>
          </div>
        </div>
      )}

      {/* THERMAL RECEIPT MODAL & PRINT VIEW */}
      {receiptModalOpen && activeReceiptOrder && (
        <div className="fixed inset-0 z-50 bg-heritage-espresso/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white border border-heritage-espresso/10 rounded-[2.5rem] w-full max-w-md overflow-hidden shadow-2xl p-6 flex flex-col no-print">
            <div className="flex justify-between items-center border-b border-heritage-espresso/10 pb-3 mb-4">
              <h3 className="font-serif italic font-bold text-base text-heritage-espresso flex items-center gap-2">
                <Receipt size={16} className="text-heritage-gold" />
                <span>Bill Receipt Preview</span>
              </h3>
              <button onClick={() => setReceiptModalOpen(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>

            {/* RECEIPT PREVIEW (Screen representation of thermal print) */}
            <div className="bg-[#FFFDF9] text-heritage-espresso p-5 rounded-2xl shadow-inner font-mono text-[11px] space-y-2 overflow-y-auto max-h-[380px] border border-heritage-espresso/20">
              <div className="text-center space-y-0.5 border-b border-heritage-espresso/30 pb-2">
                <h2 className="font-black text-base tracking-wider font-serif italic text-heritage-espresso">JAYA DHABA</h2>
                <p className="text-[10px] text-heritage-espresso/70">East Marredpally, Secunderabad</p>
                <p className="text-[10px] text-heritage-espresso/70">Ph: +91 98490 12345 • GSTIN: 36ABCDE1234F1Z5</p>
                <p className="text-[9px] text-heritage-espresso/50">FSSAI Lic: 13621014000123</p>
              </div>

              <div className="flex justify-between text-[10px] border-b border-dashed border-heritage-espresso/30 py-1.5">
                <span>Bill #{activeReceiptOrder.order_number || activeReceiptOrder.id?.slice(0, 6)}</span>
                <span>{new Date(activeReceiptOrder.created_at || Date.now()).toLocaleDateString('en-IN')}</span>
              </div>

              <div className="flex justify-between text-[10px]">
                <span>Type: {activeReceiptOrder.channel || activeReceiptOrder.order_type}</span>
                <span>Table: {activeReceiptOrder.table_label || activeReceiptOrder.table || 'Counter'}</span>
              </div>

              <div className="border-b border-dashed border-heritage-espresso/30 py-1">
                <div className="grid grid-cols-12 font-bold text-[10px] border-b border-heritage-espresso/30 pb-0.5 mb-1">
                  <span className="col-span-6">Item</span>
                  <span className="col-span-2 text-center">Qty</span>
                  <span className="col-span-2 text-right">Price</span>
                  <span className="col-span-2 text-right">Total</span>
                </div>
                {(activeReceiptOrder.items || []).map((it, idx) => (
                  <div key={idx} className="grid grid-cols-12 text-[10px] py-0.5">
                    <span className="col-span-6 truncate">{it.name} {it.special_note ? `(${it.special_note})` : ''}</span>
                    <span className="col-span-2 text-center">{it.qty}</span>
                    <span className="col-span-2 text-right">{it.unit_price}</span>
                    <span className="col-span-2 text-right font-bold">{it.unit_price * it.qty}</span>
                  </div>
                ))}
              </div>

              <div className="space-y-1 text-[10px] pt-1 border-b border-dashed border-heritage-espresso/30 pb-2">
                <div className="flex justify-between">
                  <span>Subtotal:</span>
                  <span>{formatRupee(activeReceiptOrder.subtotal)}</span>
                </div>
                {activeReceiptOrder.discount_amount > 0 && (
                  <div className="flex justify-between font-bold text-emerald-800">
                    <span>Discount:</span>
                    <span>-{formatRupee(activeReceiptOrder.discount_amount)}</span>
                  </div>
                )}
                <div className="flex justify-between">
                  <span>GST:</span>
                  <span>{formatRupee(activeReceiptOrder.tax)}</span>
                </div>
                <div className="flex justify-between font-black text-sm pt-1 border-t border-heritage-espresso/40">
                  <span>NET TOTAL:</span>
                  <span className="text-heritage-terracotta">{formatRupee(activeReceiptOrder.total)}</span>
                </div>
                <div className="flex justify-between text-[9px] text-heritage-espresso/60">
                  <span>Mode: {(activeReceiptOrder.payment_method || 'Cash').toUpperCase()}</span>
                  {activeReceiptOrder.change_returned > 0 && (
                    <span>Change: {formatRupee(activeReceiptOrder.change_returned)}</span>
                  )}
                </div>
              </div>

              <div className="text-center text-[9px] pt-2 space-y-0.5">
                <p className="font-bold">THANK YOU FOR VISITING JAYA DHABA!</p>
                <p className="italic">Taste the Heritage Flavor of Secunderabad</p>
              </div>
            </div>

            {/* Print & Share Actions */}
            <div className="flex gap-2.5 mt-5">
              <button
                onClick={() => handleSendWhatsApp(activeReceiptOrder)}
                className="flex-1 py-2.5 rounded-2xl bg-emerald-700 hover:bg-emerald-800 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-md transition-all"
              >
                <Share2 size={14} />
                <span>WhatsApp Receipt</span>
              </button>

              <button
                onClick={() => window.print()}
                className="flex-1 py-2.5 rounded-2xl bg-heritage-terracotta hover:bg-heritage-terracotta/90 text-white font-black text-xs flex items-center justify-center gap-2 shadow-md transition-all"
              >
                <Printer size={14} />
                <span>Print Thermal (80mm)</span>
              </button>
            </div>

            {/* Refund Action */}
            <div className="mt-2.5">
              <button
                type="button"
                onClick={() => {
                  setRefundTargetOrder(activeReceiptOrder);
                  setRefundModalOpen(true);
                }}
                className="w-full py-2 rounded-xl border border-rose-200 text-rose-700 bg-rose-50 hover:bg-rose-100 text-xs font-bold flex items-center justify-center gap-1.5 transition-colors"
              >
                <RotateCcw size={14} />
                <span>Issue Refund (Manager PIN Required)</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ITEM CONFIGURATION / MODIFIER DRAWER MODAL */}
      {configModalItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 animate-in fade-in duration-200">
          <div className="bg-white rounded-[2rem] border border-heritage-espresso/15 shadow-2xl max-w-lg w-full overflow-hidden flex flex-col max-h-[90vh]">
            {/* Header */}
            <div className="p-5 border-b border-heritage-espresso/10 bg-heritage-stone/20 flex items-start justify-between">
              <div>
                <div className="flex items-center gap-2">
                  <span className={`w-2.5 h-2.5 rounded-sm border ${configModalItem.is_veg ? 'border-emerald-500 bg-emerald-500/20' : 'border-red-500 bg-red-500/20'} flex items-center justify-center`}>
                    <span className={`w-1 h-1 rounded-full ${configModalItem.is_veg ? 'bg-emerald-500' : 'bg-red-500'}`} />
                  </span>
                  <h3 className="font-serif italic font-bold text-lg text-heritage-espresso">
                    {configModalItem.name}
                  </h3>
                </div>
                <p className="text-[11px] text-heritage-espresso/60 mt-0.5">
                  Customize portion and kitchen preparation options
                </p>
              </div>
              <button
                onClick={() => setConfigModalItem(null)}
                className="w-8 h-8 rounded-full bg-white border border-heritage-espresso/10 hover:bg-rose-50 hover:text-rose-600 flex items-center justify-center text-heritage-espresso/50 transition-colors shadow-sm"
              >
                <X size={16} />
              </button>
            </div>

            {/* Scrollable Content */}
            <div className="flex-1 overflow-y-auto p-5 space-y-5">
              {/* 1. PORTION SELECTION (if item has portions) */}
              {configModalItem.portions && configModalItem.portions.length > 0 && (
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[10px] font-black uppercase tracking-widest text-heritage-espresso/60">
                      Portion Size (Select 1)
                    </span>
                    <span className="text-[9px] font-bold text-heritage-gold uppercase bg-heritage-gold/10 px-2 py-0.5 rounded-full">
                      Required
                    </span>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                    {configModalItem.portions.map((p) => {
                      const isSelected = modalSelectedPortion?.id ? modalSelectedPortion.id === p.id : modalSelectedPortion?.name?.toLowerCase() === p.name?.toLowerCase();
                      return (
                        <button
                          key={p.id}
                          type="button"
                          onClick={() => setModalSelectedPortion(p)}
                          className={`p-3 rounded-2xl border text-left flex flex-col justify-between transition-all ${
                            isSelected
                              ? 'bg-amber-50 border-heritage-gold ring-2 ring-heritage-gold/30 text-heritage-espresso'
                              : 'bg-heritage-stone/20 border-heritage-espresso/10 hover:bg-white text-heritage-espresso/70'
                          }`}
                        >
                          <span className="text-xs font-black uppercase tracking-wider">{p.name}</span>
                          <span className="text-sm font-serif italic font-bold mt-1 text-heritage-espresso">
                            {formatRupee(p.price)}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* 2. MODIFIER GROUPS */}
              {(configModalItem.modifier_groups || []).map((group) => {
                const selectedIds = modalSelectedModifiers[group.id] || [];
                const isSingle = (group.max_selection || 1) === 1;
                const isSatisfied = !group.is_required || selectedIds.length >= (group.min_selection || 1);

                return (
                  <div key={group.id} className="pt-2 border-t border-heritage-espresso/10">
                    <div className="flex items-center justify-between mb-2">
                      <div>
                        <span className="text-xs font-bold text-heritage-espresso">{group.name}</span>
                        <div className="text-[9px] text-heritage-espresso/50">
                          {isSingle
                            ? (group.is_required ? 'Select exactly 1 option' : 'Optional (Choose up to 1)')
                            : `Select ${group.min_selection || 0} to ${group.max_selection || 'any'} options`}
                        </div>
                      </div>
                      <span className={`text-[9px] font-black uppercase px-2 py-0.5 rounded-full ${
                        group.is_required
                          ? (isSatisfied ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-rose-50 text-rose-700 border border-rose-200')
                          : 'bg-heritage-stone/30 text-heritage-espresso/60'
                      }`}>
                        {group.is_required ? (isSatisfied ? 'Satisfied' : 'Required') : 'Optional'}
                      </span>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {(group.options || []).map((opt) => {
                        const isSelected = selectedIds.includes(opt.id);
                        return (
                          <button
                            key={opt.id}
                            type="button"
                            onClick={() => toggleModifierOption(group.id, opt.id, group.max_selection || 1)}
                            className={`p-2.5 rounded-2xl border flex items-center justify-between text-left transition-all ${
                              isSelected
                                ? 'bg-amber-50/80 border-heritage-gold ring-1 ring-heritage-gold/40 text-heritage-espresso font-bold'
                                : 'bg-white border-heritage-espresso/10 hover:bg-heritage-stone/20 text-heritage-espresso/80'
                            }`}
                          >
                            <div className="flex items-center gap-2">
                              <span className={`w-4 h-4 rounded-full border flex items-center justify-center transition-colors ${
                                isSelected ? 'border-heritage-gold bg-heritage-gold text-white' : 'border-heritage-espresso/30 bg-white'
                              }`}>
                                {isSelected && <Check size={10} strokeWidth={3} />}
                              </span>
                              <span className="text-xs">{opt.name}</span>
                            </div>
                            <span className="text-xs font-serif italic text-heritage-espresso/70 font-bold">
                              {Number(opt.price || 0) > 0 ? `+${formatRupee(opt.price)}` : 'Free'}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                );
              })}

              {/* 3. SPECIAL CHEF INSTRUCTIONS */}
              <div className="pt-2 border-t border-heritage-espresso/10">
                <span className="text-[10px] font-black uppercase tracking-widest text-heritage-espresso/60 block mb-1.5">
                  Special Kitchen Note
                </span>
                <input
                  type="text"
                  value={modalSpecialNote}
                  onChange={(e) => setModalSpecialNote(e.target.value)}
                  placeholder="e.g. Extra spicy, less oil, well cooked..."
                  className="w-full bg-heritage-stone/20 border border-heritage-espresso/10 rounded-2xl px-3.5 py-2 text-xs text-heritage-espresso font-bold outline-none focus:border-heritage-gold focus:bg-white"
                />
              </div>
            </div>

            {/* Footer with Price and Add Button */}
            <div className="p-4 border-t border-heritage-espresso/10 bg-heritage-stone/30 flex items-center justify-between gap-3">
              {/* Qty Stepper */}
              <div className="flex items-center gap-1.5 bg-white rounded-2xl p-1.5 border border-heritage-espresso/10 shadow-sm">
                <button
                  type="button"
                  onClick={() => setModalQty((q) => Math.max(1, q - 1))}
                  className="w-8 h-8 rounded-xl flex items-center justify-center text-heritage-espresso/70 hover:text-heritage-espresso hover:bg-heritage-stone/40 font-bold transition-colors"
                >
                  -
                </button>
                <span className="w-8 text-center text-sm font-bold text-heritage-espresso">{modalQty}</span>
                <button
                  type="button"
                  onClick={() => setModalQty((q) => q + 1)}
                  className="w-8 h-8 rounded-xl flex items-center justify-center text-heritage-espresso/70 hover:text-heritage-espresso hover:bg-heritage-stone/40 font-bold transition-colors"
                >
                  +
                </button>
              </div>

              {/* Total & Submit Button */}
              {(() => {
                const basePrice = Number(modalSelectedPortion?.price ?? configModalItem.price ?? 0);
                let modPrice = 0;
                (configModalItem.modifier_groups || []).forEach((g) => {
                  const sIds = new Set(modalSelectedModifiers[g.id] || []);
                  (g.options || []).forEach((o) => {
                    if (sIds.has(o.id)) modPrice += Number(o.price || 0);
                  });
                });
                const lineTotal = (basePrice + modPrice) * modalQty;

                return (
                  <button
                    type="button"
                    onClick={handleAddConfiguredItem}
                    className="flex-1 py-3 px-5 rounded-2xl bg-heritage-gold hover:bg-heritage-gold/90 text-white font-black text-xs flex items-center justify-between shadow-lg hover:shadow-xl transition-all"
                  >
                    <span>Add to Ticket</span>
                    <span className="font-serif italic font-bold text-sm tracking-tight">
                      {formatRupee(lineTotal)}
                    </span>
                  </button>
                );
              })()}
            </div>
          </div>
        </div>
      )}

      {/* DEDICATED THERMAL PRINT CONTAINER (Visible only in @media print) */}
      <div className="hidden print:block thermal-receipt-print-area font-mono text-black bg-white p-2">
        <style dangerouslySetInnerHTML={{ __html: `
          @media print {
            body * { visibility: hidden; }
            .thermal-receipt-print-area, .thermal-receipt-print-area * { visibility: visible; }
            .thermal-receipt-print-area {
              position: absolute;
              left: 0;
              top: 0;
              width: 80mm;
              font-family: monospace;
              color: black;
              background: white;
            }
          }
        `}} />
        {activeReceiptOrder && (
          <div className="w-[78mm] text-[11px] leading-tight space-y-1">
            <div className="text-center pb-2 border-b border-black">
              <h2 className="font-black text-sm tracking-wider">JAYA DHABA</h2>
              <p className="text-[9px]">East Marredpally, Secunderabad</p>
              <p className="text-[9px]">Ph: +91 98490 12345 | GSTIN: 36ABCDE1234F1Z5</p>
            </div>
            <div className="flex justify-between text-[10px] py-1 border-b border-dashed border-black">
              <span>Bill #{activeReceiptOrder.order_number}</span>
              <span>{new Date(activeReceiptOrder.created_at || Date.now()).toLocaleDateString('en-IN')}</span>
            </div>
            <div className="py-1 border-b border-dashed border-black">
              {(activeReceiptOrder.items || []).map((it, idx) => (
                <div key={idx} className="flex justify-between py-0.5">
                  <span className="truncate max-w-[45mm]">{it.qty}x {it.name}</span>
                  <span className="font-bold">{it.unit_price * it.qty}</span>
                </div>
              ))}
            </div>
            <div className="py-1 space-y-0.5 text-[10px]">
              <div className="flex justify-between">
                <span>Subtotal:</span>
                <span>{activeReceiptOrder.subtotal}</span>
              </div>
              <div className="flex justify-between">
                <span>Tax:</span>
                <span>{activeReceiptOrder.tax}</span>
              </div>
              <div className="flex justify-between font-black text-xs pt-1 border-t border-black">
                <span>TOTAL:</span>
                <span>₹{activeReceiptOrder.total}</span>
              </div>
            </div>
            <div className="text-center text-[9px] pt-3 border-t border-dashed border-black">
              <p>*** THANK YOU! VISIT AGAIN ***</p>
            </div>
          </div>
        )}
      </div>

      {/* RECENT ORDERS MODAL */}
      {recentOrdersOpen && (
        <div className="fixed inset-0 z-50 bg-heritage-espresso/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white border border-heritage-espresso/10 rounded-[2.5rem] w-full max-w-2xl overflow-hidden shadow-2xl flex flex-col max-h-[85vh]">
            <div className="p-6 border-b border-heritage-espresso/10 flex items-center justify-between bg-heritage-stone/20">
              <div className="flex items-center gap-2">
                <History size={18} className="text-heritage-gold" />
                <h3 className="font-serif italic font-bold text-lg text-heritage-espresso">Recent Shift Orders</h3>
              </div>
              <button onClick={() => setRecentOrdersOpen(false)} className="p-2 rounded-xl text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-3">
              {recentOrders.length === 0 ? (
                <div className="text-center py-8 text-xs text-heritage-espresso/60">
                  No recent orders found for active shift.
                </div>
              ) : (
                recentOrders.map((ord) => (
                  <div
                    key={ord.id}
                    className="p-4 rounded-2xl bg-heritage-stone/10 border border-heritage-espresso/10 flex items-center justify-between shadow-sm"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-sm text-heritage-espresso">#{ord.order_number}</span>
                        <span className="text-[10px] px-2 py-0.5 rounded-full bg-heritage-gold/20 font-bold uppercase text-heritage-espresso">
                          {ord.channel || ord.order_type}
                        </span>
                        <span className="text-[10px] font-bold text-heritage-espresso/60">
                          {ord.table_label ? `Table ${ord.table_label}` : 'Counter'}
                        </span>
                      </div>
                      <div className="text-[11px] text-heritage-espresso/60 mt-0.5">
                        {new Date(ord.created_at).toLocaleTimeString('en-IN')} • {ord.items_count || (ord.items || []).length} items • Status: <strong className="uppercase">{ord.status}</strong>
                      </div>
                    </div>

                    <div className="flex items-center gap-3">
                      <span className="font-mono font-black text-sm text-heritage-terracotta">
                        {formatRupee(ord.total)}
                      </span>

                      <div className="flex items-center gap-1.5">
                        <button
                          onClick={() => {
                            setActiveReceiptOrder(ord);
                            setReceiptModalOpen(true);
                          }}
                          className="px-2.5 py-1 rounded-xl bg-white border border-heritage-espresso/15 text-xs font-bold text-heritage-espresso hover:bg-heritage-stone/40"
                          title="View Receipt"
                        >
                          <Receipt size={14} />
                        </button>

                        <button
                          onClick={() => {
                            setSplitTargetOrder(ord);
                            setSplitModalOpen(true);
                          }}
                          className="px-2.5 py-1 rounded-xl bg-white border border-heritage-espresso/15 text-xs font-bold text-heritage-espresso hover:bg-heritage-stone/40"
                          title="Split Bill"
                        >
                          <Scissors size={14} />
                        </button>

                        <button
                          onClick={() => {
                            setRefundTargetOrder(ord);
                            setRefundModalOpen(true);
                          }}
                          className="px-2.5 py-1 rounded-xl border border-rose-200 bg-rose-50 text-xs font-bold text-rose-700 hover:bg-rose-100"
                          title="Refund"
                        >
                          <RotateCcw size={14} />
                        </button>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>

            <div className="p-4 border-t border-heritage-espresso/10 bg-white flex justify-end">
              <button
                onClick={() => setRecentOrdersOpen(false)}
                className="px-5 py-2 rounded-xl border border-heritage-espresso/20 text-heritage-espresso font-bold text-xs"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* GATE 3A.2 MODALS */}
      <SplitBillModal
        order={splitTargetOrder}
        isOpen={splitModalOpen}
        onClose={() => setSplitModalOpen(false)}
        onOrderUpdated={() => {
          loadInitialData();
        }}
        onOpenPaymentForSplit={(split) => {
          setMultiTenderTargetOrder(splitTargetOrder);
          setMultiTenderTargetSplit(split);
          setMultiTenderOpen(true);
        }}
      />

      <MultiTenderPaymentSheet
        order={multiTenderTargetOrder}
        split={multiTenderTargetSplit}
        isOpen={multiTenderOpen}
        onClose={() => {
          setMultiTenderOpen(false);
          setMultiTenderTargetSplit(null);
        }}
        onSuccess={(settledOrder) => {
          if (settledOrder) {
            setActiveReceiptOrder(settledOrder);
            setReceiptModalOpen(true);
          }
          clearTicket();
          loadInitialData();
          if (splitModalOpen) {
            setSplitModalOpen(false);
          }
        }}
      />

      <RefundModal
        order={refundTargetOrder}
        isOpen={refundModalOpen}
        onClose={() => setRefundModalOpen(false)}
        onSuccess={() => {
          toast('Refund completed and recorded in financial audit ledger', 'success');
          loadInitialData();
        }}
      />

      {pinPadOpen && (
        <PinEntryPad
          onAuthenticated={(staff) => {
            setPinPadOpen(false);
            if (staff?.name) setWaiterName(staff.name);
            toast(`Authenticated as ${staff.name} (${staff.role_title || 'Staff'})`, 'success');
          }}
          onCancel={() => setPinPadOpen(false)}
        />
      )}

      {/* Offline Sync & Hardware Modal (Phase 4.7) */}
      {syncDrawerOpen && (
        <div className="fixed inset-0 bg-heritage-espresso/70 backdrop-blur-xs flex items-center justify-center p-4 z-50 animate-fade-in">
          <div className="bg-heritage-cream w-full max-w-2xl rounded-3xl border border-heritage-espresso/20 shadow-2xl overflow-hidden flex flex-col max-h-[85vh]">
            {/* Header */}
            <div className="bg-heritage-espresso text-heritage-cream px-6 py-4 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className={`p-2 rounded-xl ${syncState.isOnline ? 'bg-emerald-500/20 text-emerald-400' : 'bg-amber-500/20 text-amber-400'}`}>
                  {syncState.isOnline ? <Wifi size={20} /> : <WifiOff size={20} />}
                </div>
                <div>
                  <h3 className="font-serif font-bold text-lg leading-tight">Offline POS & Hardware Hub</h3>
                  <p className="text-xs text-heritage-cream/60">
                    Network: <span className="font-bold">{syncState.isOnline ? 'ONLINE' : 'OFFLINE (Local Queue)'}</span> • Auto-Sync: 15s
                  </p>
                </div>
              </div>
              <button
                onClick={() => setSyncDrawerOpen(false)}
                className="p-1.5 rounded-lg hover:bg-white/10 text-heritage-cream/70 hover:text-white transition-colors"
              >
                <X size={20} />
              </button>
            </div>

            {/* Content & Metrics */}
            <div className="p-6 space-y-5 overflow-y-auto flex-1">
              <div className="grid grid-cols-3 gap-3">
                <div className="bg-white p-3.5 rounded-2xl border border-heritage-espresso/10 text-center">
                  <p className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/60">Pending Sync</p>
                  <p className="text-2xl font-bold text-heritage-espresso mt-1">{syncState.stats.pendingOrders || 0}</p>
                </div>
                <div className="bg-white p-3.5 rounded-2xl border border-heritage-espresso/10 text-center">
                  <p className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/60">Conflicts</p>
                  <p className="text-2xl font-bold text-amber-600 mt-1">{syncState.stats.conflictOrders || 0}</p>
                </div>
                <div className="bg-white p-3.5 rounded-2xl border border-heritage-espresso/10 text-center">
                  <p className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/60">Spooler Jobs</p>
                  <p className="text-2xl font-bold text-heritage-espresso mt-1">{syncState.stats.queuedPrintJobs || 0}</p>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex items-center gap-3">
                <button
                  onClick={handleManualSync}
                  disabled={syncState.isSyncing || !syncState.isOnline}
                  className={`flex-1 py-3 px-4 rounded-xl font-bold text-sm flex items-center justify-center gap-2 transition-all ${
                    syncState.isSyncing || !syncState.isOnline
                      ? 'bg-heritage-stone/40 text-heritage-espresso/40 cursor-not-allowed'
                      : 'bg-heritage-espresso text-heritage-cream hover:bg-heritage-espresso/90 shadow-md'
                  }`}
                >
                  <CloudDownload size={16} />
                  <span>{syncState.isSyncing ? 'Synchronizing with Cloud...' : 'Sync Pending Orders Now'}</span>
                </button>
                <button
                  onClick={async () => {
                    await clearSyncedData();
                    loadOfflineOrdersList();
                    toast('Cleared synced local archive', 'info');
                  }}
                  className="py-3 px-4 rounded-xl border border-heritage-espresso/20 text-xs font-bold text-heritage-espresso hover:bg-white transition-colors"
                >
                  Clear Synced
                </button>
              </div>

              {/* Offline Orders Queue Table */}
              <div>
                <h4 className="text-xs font-black uppercase tracking-wider text-heritage-espresso/70 mb-2">
                  Local Terminal Order Queue ({offlineOrdersList.length})
                </h4>
                {offlineOrdersList.length === 0 ? (
                  <div className="bg-white rounded-2xl border border-dashed border-heritage-espresso/20 p-8 text-center text-sm text-heritage-espresso/50">
                    No orders in local storage. All terminal bills are synchronized.
                  </div>
                ) : (
                  <div className="bg-white rounded-2xl border border-heritage-espresso/10 overflow-hidden divide-y divide-heritage-espresso/5 max-h-60 overflow-y-auto">
                    {offlineOrdersList.map((order) => (
                      <div key={order.offline_ref} className="p-3 flex items-center justify-between text-xs hover:bg-heritage-stone/20">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-heritage-espresso">Ref #{order.offline_ref}</span>
                            <span className={`px-2 py-0.5 rounded-full text-[9px] font-black uppercase ${
                              order.sync_status === 'synced'
                                ? 'bg-emerald-100 text-emerald-800'
                                : order.sync_status === 'conflict'
                                ? 'bg-amber-100 text-amber-800'
                                : 'bg-blue-100 text-blue-800'
                            }`}>
                              {order.sync_status || 'pending'}
                            </span>
                          </div>
                          <p className="text-[11px] text-heritage-espresso/60 mt-0.5">
                            {order.channel} • {order.items?.length || 0} items • {order.customer_name || 'Walk-in'}
                          </p>
                        </div>
                        <div className="text-right">
                          <span className="font-mono font-bold text-heritage-espresso">{formatRupee(order.total || 0)}</span>
                          <p className="text-[10px] text-heritage-espresso/40">
                            {order.created_at ? new Date(order.created_at).toLocaleTimeString() : ''}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Footer */}
            <div className="bg-white border-t border-heritage-espresso/10 px-6 py-3.5 flex justify-end">
              <button
                onClick={() => setSyncDrawerOpen(false)}
                className="px-5 py-2 rounded-xl bg-heritage-espresso text-heritage-cream text-xs font-bold hover:bg-heritage-espresso/90 transition-colors"
              >
                Close Hub
              </button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}
