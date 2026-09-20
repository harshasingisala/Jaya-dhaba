import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Bell,
  CheckCircle2,
  ChefHat,
  Clock,
  ExternalLink,
  Flame,
  Maximize,
  Minimize,
  Play,
  RefreshCw,
  RotateCcw,
  Search,
  SlidersHorizontal,
  Sparkles,
  ToggleLeft,
  ToggleRight,
  User,
  Utensils,
  Volume2,
  X,
} from 'lucide-react';
import api from '../../../api';
import { createTicketedEventSource } from '../../../api/realtime';
import { useToast } from '../../../components/Toast';
import { installAdminAudioUnlock, playNewOrderSound } from '../../../utils/adminAudio';

const URGENCY_STYLES = {
  NORMAL: {
    badge: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20',
    card: 'border-slate-800 bg-slate-900/95',
    timer: 'text-emerald-400',
  },
  ATTENTION: {
    badge: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    card: 'border-amber-500/40 bg-slate-900/95 shadow-lg shadow-amber-500/5',
    timer: 'text-amber-400 font-bold',
  },
  DELAYED: {
    badge: 'bg-rose-500/20 text-rose-300 border-rose-500/40 animate-pulse',
    card: 'border-rose-500/60 bg-slate-900/95 shadow-xl shadow-rose-500/10',
    timer: 'text-rose-400 font-black animate-pulse',
  },
};

function formatTimer(seconds) {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export default function KitchenDisplay() {
  const { show: toast } = useToast();

  const [stations, setStations] = useState([]);
  const [selectedStationId, setSelectedStationId] = useState('all');
  const [tickets, setTickets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [filterStage, setFilterStage] = useState('ACTIVE'); // 'ACTIVE' | 'COMPLETED'
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [currentTime, setCurrentTime] = useState(Date.now());

  // 86 Items modal
  const [modal86Open, setModal86Open] = useState(false);
  const [menuItems, setMenuItems] = useState([]);
  const [search86, setSearch86] = useState('');
  const [loading86, setLoading86] = useState(false);

  // Audio unlock
  useEffect(() => {
    installAdminAudioUnlock();
  }, []);

  // Live timer tick every second
  useEffect(() => {
    const timer = setInterval(() => setCurrentTime(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  // Fetch stations
  const fetchStations = useCallback(async () => {
    try {
      const res = await api.get('/api/kds/stations');
      if (res.data?.success) {
        setStations(res.data.stations || []);
      }
    } catch {
      // Ignore
    }
  }, []);

  // Fetch tickets
  const fetchTickets = useCallback(async (isSilent = false) => {
    if (!isSilent) setLoading(true);
    else setRefreshing(true);
    try {
      const statusParam = filterStage === 'ACTIVE' ? 'PENDING,PREPARING,READY' : 'SERVED';
      const stationParam = selectedStationId !== 'all' ? `&station_id=${selectedStationId}` : '';
      const res = await api.get(`/api/kds/tickets?status=${statusParam}${stationParam}`);
      if (res.data?.success) {
        setTickets(res.data.tickets || []);
      }
    } catch (err) {
      toast(err.response?.data?.message || 'Failed to load kitchen tickets', 'error');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [filterStage, selectedStationId, toast]);

  useEffect(() => {
    fetchStations();
  }, [fetchStations]);

  useEffect(() => {
    fetchTickets();
  }, [fetchTickets]);

  // Realtime SSE listener
  useEffect(() => {
    const sse = createTicketedEventSource('/api/events/subscribe', {
      onMessage: (event) => {
        try {
          const payload = JSON.parse(event.data || '{}');
          if (event.type === 'kds_update' || payload.action === 'kots_created') {
            if (payload.action === 'kots_created' || payload.action === 'addon_kot_created') {
              playNewOrderSound();
              toast('New KOT ticket received in kitchen!', 'info');
            }
            fetchTickets(true);
            fetchStations();
          }
        } catch {
          // Ignore
        }
      },
      onError: () => {},
    });

    return () => {
      sse.close();
    };
  }, [fetchTickets, fetchStations, toast]);

  // Bump KOT ticket
  const handleBump = async (kotId) => {
    try {
      const res = await api.post(`/api/kds/tickets/${kotId}/bump`);
      if (res.data?.success) {
        toast(res.data.message || 'Ticket bumped', 'success');
        fetchTickets(true);
        fetchStations();
      }
    } catch (err) {
      toast(err.response?.data?.message || 'Failed to bump ticket', 'error');
    }
  };

  // Recall KOT ticket
  const handleRecall = async (kotId) => {
    try {
      const res = await api.post(`/api/kds/tickets/${kotId}/recall`);
      if (res.data?.success) {
        toast(res.data.message || 'Ticket recalled', 'info');
        fetchTickets(true);
        fetchStations();
      }
    } catch (err) {
      toast(err.response?.data?.message || 'Failed to recall ticket', 'error');
    }
  };

  // Toggle Fullscreen
  const toggleFullscreen = () => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen?.().catch(() => {});
      setIsFullscreen(true);
    } else {
      document.exitFullscreen?.().catch(() => {});
      setIsFullscreen(false);
    }
  };

  // Open 86 modal
  const open86Modal = async () => {
    setModal86Open(true);
    setLoading86(true);
    try {
      const res = await api.get('/api/menu');
      const items = res.data?.items || res.data?.data || [];
      setMenuItems(items);
    } catch {
      toast('Failed to load menu items', 'error');
    } finally {
      setLoading86(false);
    }
  };

  // Toggle 86 status on an item
  const handleToggle86 = async (itemId, currentAvail) => {
    try {
      const res = await api.post(`/api/kds/items/${itemId}/toggle-86`, {
        available: !currentAvail,
      });
      if (res.data?.success) {
        setMenuItems((prev) =>
          prev.map((it) => (it.id === itemId ? { ...it, available: res.data.available } : it))
        );
        toast(res.data.message, res.data.available ? 'success' : 'info');
      }
    } catch (err) {
      toast(err.response?.data?.message || 'Failed to toggle availability', 'error');
    }
  };

  // Filtered 86 items
  const filtered86Items = useMemo(() => {
    if (!search86.trim()) return menuItems;
    const query = search86.toLowerCase();
    return menuItems.filter((it) => String(it.name || '').toLowerCase().includes(query));
  }, [menuItems, search86]);

  return (
    <div className="min-h-screen bg-[#090D14] text-slate-100 flex flex-col select-none font-sans">
      {/* Top Touch Navigation Header */}
      <header className="px-4 py-3 bg-[#0D121D] border-b border-slate-800 shrink-0 flex flex-wrap items-center justify-between gap-3 sticky top-0 z-30 shadow-md">
        {/* Brand & Station Info */}
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-center text-amber-400">
            <ChefHat size={22} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-sm font-black tracking-wider uppercase text-white">
                KDS • Kitchen Operating System
              </span>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-black uppercase bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-ping" /> Live
              </span>
            </div>
            <p className="text-[11px] text-slate-400">Touchscreen Station Tickets</p>
          </div>
        </div>

        {/* Station Navigation Tabs */}
        <div className="flex items-center gap-1.5 overflow-x-auto max-w-2xl py-1 no-scrollbar">
          <button
            onClick={() => setSelectedStationId('all')}
            className={`px-3.5 py-2 rounded-xl text-xs font-black uppercase tracking-wider transition-all shrink-0 ${
              selectedStationId === 'all'
                ? 'bg-amber-500 text-slate-950 shadow-md shadow-amber-500/10'
                : 'bg-slate-800/80 text-slate-300 hover:bg-slate-800'
            }`}
          >
            All Stations
          </button>
          {stations.map((st) => {
            const activeCount = (st.ticket_counts?.pending || 0) + (st.ticket_counts?.preparing || 0) + (st.ticket_counts?.ready || 0);
            return (
              <button
                key={st.id}
                onClick={() => setSelectedStationId(st.id)}
                className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-black uppercase tracking-wider transition-all shrink-0 ${
                  selectedStationId === st.id
                    ? 'bg-amber-500 text-slate-950 shadow-md shadow-amber-500/10'
                    : 'bg-slate-800/80 text-slate-300 hover:bg-slate-800'
                }`}
              >
                <span>{st.name}</span>
                {activeCount > 0 && (
                  <span
                    className={`px-1.5 py-0.2 rounded-full text-[10px] font-mono font-bold ${
                      selectedStationId === st.id
                        ? 'bg-slate-950 text-amber-400'
                        : 'bg-amber-500/20 text-amber-400'
                    }`}
                  >
                    {activeCount}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {/* Action Controls */}
        <div className="flex items-center gap-2">
          {/* Active / Served toggle */}
          <div className="flex rounded-xl bg-slate-800/80 p-1 border border-slate-700/50">
            <button
              onClick={() => setFilterStage('ACTIVE')}
              className={`px-3 py-1 text-xs font-black uppercase rounded-lg transition-colors ${
                filterStage === 'ACTIVE' ? 'bg-amber-500 text-slate-950' : 'text-slate-400 hover:text-white'
              }`}
            >
              Active
            </button>
            <button
              onClick={() => setFilterStage('COMPLETED')}
              className={`px-3 py-1 text-xs font-black uppercase rounded-lg transition-colors ${
                filterStage === 'COMPLETED' ? 'bg-amber-500 text-slate-950' : 'text-slate-400 hover:text-white'
              }`}
            >
              Served
            </button>
          </div>

          {/* 86 Out-of-stock modal button */}
          <button
            onClick={open86Modal}
            className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-400 hover:bg-rose-500/20 text-xs font-bold transition-colors"
            title="Mark dish as 86 (Out of stock)"
          >
            <AlertCircle size={14} />
            <span>86'd Items</span>
          </button>

          {/* Refresh */}
          <button
            onClick={() => fetchTickets(true)}
            disabled={refreshing}
            className="w-10 h-10 rounded-xl bg-slate-800 text-slate-300 hover:text-white grid place-items-center transition-colors"
            title="Refresh ticket queue"
          >
            <RefreshCw size={16} className={refreshing ? 'animate-spin' : ''} />
          </button>

          {/* Fullscreen Button */}
          <button
            onClick={toggleFullscreen}
            className="w-10 h-10 rounded-xl bg-slate-800 text-slate-300 hover:text-white grid place-items-center transition-colors"
            title="Toggle fullscreen display"
          >
            {isFullscreen ? <Minimize size={16} /> : <Maximize size={16} />}
          </button>
        </div>
      </header>

      {/* Main KDS Tickets Wall */}
      <main className="flex-1 p-4 md:p-6 overflow-y-auto">
        {loading ? (
          <div className="h-96 flex items-center justify-center text-slate-500 font-mono text-sm">
            <RefreshCw className="animate-spin mr-2" size={20} /> Loading kitchen queue...
          </div>
        ) : tickets.length === 0 ? (
          <div className="h-96 flex flex-col items-center justify-center text-slate-500 space-y-2 border border-dashed border-slate-800 rounded-3xl">
            <CheckCircle2 size={48} className="text-emerald-500/40" />
            <p className="text-lg font-bold text-slate-400">Queue is clear</p>
            <p className="text-xs text-slate-600">All tickets have been cooked, plated, and served.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 2xl:grid-cols-5 gap-4">
            {tickets.map((ticket) => {
              // Realtime live timer calculation
              let elapsedSeconds = ticket.elapsed_seconds || 0;
              if (ticket.created_at) {
                const start = new Date(ticket.created_at).getTime();
                elapsedSeconds = Math.max(0, Math.floor((currentTime - start) / 1000));
              }

              let urgencyLevel = 'NORMAL';
              if (elapsedSeconds > 1200) urgencyLevel = 'DELAYED';
              else if (elapsedSeconds > 600) urgencyLevel = 'ATTENTION';

              const urgencyStyle = URGENCY_STYLES[urgencyLevel] || URGENCY_STYLES.NORMAL;
              const isAddon = ticket.kot_type === 'ADDON';
              const isHighPriority = ticket.priority && ticket.priority !== 'NORMAL';

              return (
                <article
                  key={ticket.id}
                  className={`flex flex-col rounded-2xl border p-4 shadow-xl transition-all ${urgencyStyle.card}`}
                >
                  {/* ADDON / PRIORITY BANNER */}
                  {isAddon && (
                    <div className="mb-2 -mx-4 -mt-4 bg-amber-500 text-slate-950 py-1 px-3 text-[10px] font-black uppercase tracking-widest text-center rounded-t-2xl flex items-center justify-center gap-1.5">
                      <Sparkles size={11} /> ADD-ON TICKET
                    </div>
                  )}
                  {isHighPriority && !isAddon && (
                    <div className="mb-2 -mx-4 -mt-4 bg-rose-600 text-white py-1 px-3 text-[10px] font-black uppercase tracking-widest text-center rounded-t-2xl flex items-center justify-center gap-1.5">
                      <AlertTriangle size={11} /> PRIORITY: {ticket.priority}
                    </div>
                  )}

                  {/* Header: KOT Number, Table, Station */}
                  <div className="flex items-start justify-between gap-2 border-b border-slate-800 pb-2.5">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xl font-black text-white">
                          #{ticket.kot_number}
                        </span>
                        <span className="px-2 py-0.5 rounded-lg bg-amber-500/15 border border-amber-500/30 text-amber-400 font-mono text-xs font-black">
                          {ticket.table_label || 'Takeaway'}
                        </span>
                      </div>
                      <span className="text-[10px] uppercase font-bold text-slate-400 tracking-wider block mt-0.5">
                        {ticket.station_name || 'Kitchen'}
                      </span>
                    </div>

                    {/* Urgency Live Timer */}
                    <div className="text-right">
                      <div className={`font-mono text-sm ${urgencyStyle.timer}`}>
                        {formatTimer(elapsedSeconds)}
                      </div>
                      <span className="text-[9px] font-bold text-slate-500 uppercase">
                        {ticket.waiter_name ? `W: ${ticket.waiter_name}` : `Ord #${ticket.order_number || ''}`}
                      </span>
                    </div>
                  </div>

                  {/* Items List (Large easy-to-read text for tablet) */}
                  <div className="flex-1 py-3 space-y-2.5 overflow-y-auto max-h-64">
                    {ticket.items?.map((item) => (
                      <div key={item.id} className="flex items-start justify-between gap-2 text-sm">
                        <div className="flex items-start gap-2">
                          <span className="font-mono font-black text-amber-400 text-base leading-none">
                            {item.quantity}x
                          </span>
                          <div>
                            <span className="font-bold text-slate-100 leading-tight block">
                              {item.item_name}
                            </span>
                            {item.notes && (
                              <span className="text-xs text-amber-300/90 font-medium italic block bg-amber-500/10 rounded px-1.5 py-0.5 mt-0.5">
                                Note: {item.notes}
                              </span>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* Footer Action Buttons (Large touch targets) */}
                  <div className="pt-2 border-t border-slate-800 flex items-center gap-2">
                    {ticket.status === 'PENDING' && (
                      <button
                        onClick={() => handleBump(ticket.id)}
                        className="flex-1 min-h-[46px] rounded-xl bg-amber-500 text-slate-950 font-black text-xs uppercase tracking-wider hover:bg-amber-400 active:scale-[0.98] transition-all flex items-center justify-center gap-1.5 shadow-md shadow-amber-500/10"
                      >
                        <Play size={15} /> Start Prep
                      </button>
                    )}

                    {ticket.status === 'PREPARING' && (
                      <button
                        onClick={() => handleBump(ticket.id)}
                        className="flex-1 min-h-[46px] rounded-xl bg-emerald-500 text-slate-950 font-black text-xs uppercase tracking-wider hover:bg-emerald-400 active:scale-[0.98] transition-all flex items-center justify-center gap-1.5 shadow-md shadow-emerald-500/10"
                      >
                        <CheckCircle2 size={16} /> Mark Ready
                      </button>
                    )}

                    {ticket.status === 'READY' && (
                      <button
                        onClick={() => handleBump(ticket.id)}
                        className="flex-1 min-h-[46px] rounded-xl bg-indigo-500 text-white font-black text-xs uppercase tracking-wider hover:bg-indigo-400 active:scale-[0.98] transition-all flex items-center justify-center gap-1.5 shadow-md shadow-indigo-500/10"
                      >
                        <Utensils size={15} /> Served
                      </button>
                    )}

                    {ticket.status !== 'PENDING' && (
                      <button
                        onClick={() => handleRecall(ticket.id)}
                        className="min-h-[46px] w-12 rounded-xl bg-slate-800 text-slate-400 hover:text-white active:scale-[0.98] transition-all grid place-items-center"
                        title="Recall ticket to previous state"
                      >
                        <RotateCcw size={15} />
                      </button>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </main>

      {/* 86 Out of Stock Modal */}
      {modal86Open && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-lg bg-[#0E131F] rounded-3xl p-6 border border-slate-800 shadow-2xl space-y-4 animate-in zoom-in-95">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div>
                <h3 className="text-lg font-black text-white flex items-center gap-2">
                  <AlertCircle className="text-rose-500" size={20} />
                  Kitchen 86 • Item Availability Control
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Toggle items unavailable to immediately block ordering in POS and Online Menu.
                </p>
              </div>
              <button onClick={() => setModal86Open(false)} className="text-slate-400 hover:text-white">
                <X size={20} />
              </button>
            </div>

            {/* Search */}
            <div className="relative">
              <Search size={15} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                placeholder="Search dish to mark 86 (unavailable)..."
                value={search86}
                onChange={(e) => setSearch86(e.target.value)}
                className="w-full pl-10 pr-3 py-2 text-xs rounded-xl border border-slate-700 bg-slate-900 text-white placeholder-slate-500 outline-none focus:ring-2 focus:ring-amber-500"
              />
            </div>

            {/* List */}
            <div className="max-h-72 overflow-y-auto space-y-1.5 pr-1">
              {loading86 ? (
                <div className="py-8 text-center text-xs text-slate-400">Loading dishes...</div>
              ) : filtered86Items.length === 0 ? (
                <div className="py-8 text-center text-xs text-slate-500">No dishes matching query</div>
              ) : (
                filtered86Items.map((item) => (
                  <div
                    key={item.id}
                    className={`flex items-center justify-between p-3 rounded-xl border transition-colors ${
                      item.available
                        ? 'bg-slate-900/60 border-slate-800 text-slate-200'
                        : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
                    }`}
                  >
                    <div>
                      <span className="font-bold text-xs block">{item.name}</span>
                      <span className="text-[10px] text-slate-400 font-mono">₹{item.price}</span>
                    </div>

                    <button
                      onClick={() => handleToggle86(item.id, item.available)}
                      className={`px-3 py-1.5 rounded-lg text-[10px] font-black uppercase tracking-wider transition-colors ${
                        item.available
                          ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 hover:bg-rose-500 hover:text-white'
                          : 'bg-rose-600 text-white shadow-sm'
                      }`}
                    >
                      {item.available ? 'Available' : '86 (Out of Stock)'}
                    </button>
                  </div>
                ))
              )}
            </div>

            <div className="pt-2 border-t border-slate-800 flex justify-end">
              <button
                onClick={() => setModal86Open(false)}
                className="px-4 py-2 text-xs font-bold rounded-xl bg-slate-800 text-white hover:bg-slate-700"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
