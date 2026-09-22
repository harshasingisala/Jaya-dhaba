import React, { useEffect, useMemo, useRef, useState } from "react";
import { Copy, MessageCircle, Send, Trash2, X, Mic, MicOff, ShoppingBag, AlertTriangle, CheckCircle2 } from "lucide-react";
import { apiUrl } from "../api/config";
import { useApp } from "../context/AppContext";

type Role = "user" | "assistant";
type CartAction = {
  item_id?: string;
  name: string;
  quantity: number;
  price: number;
  is_veg?: boolean;
  action: "ADD" | "REMOVE";
};

type ChatMessage = {
  id: string;
  role: Role;
  content: string;
  streaming?: boolean;
  staffAlert?: boolean;
  cartActions?: CartAction[];
  ts: string;
};

const DEFAULT_QUICK_CHIPS = [
  "What's good today?",
  "Veg options?",
  "Enti specials?",
  "Add 2 Chicken Biryani",
  "How long will my food take?"
];
const SESSION_KEY = "jaya_chat_messages";

function uuid() {
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function renderMarkdown(input: string) {
  return input.split("\n").map((line, lineIndex) => {
    const content = line.replace(/^\s*-\s+/, "");
    const parts = content.split(/(\*\*.+?\*\*)/g).map((part, partIndex) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return <strong key={partIndex} className="font-semibold text-heritage-gold-dark">{part.slice(2, -2)}</strong>;
      }
      return <React.Fragment key={partIndex}>{part}</React.Fragment>;
    });
    return (
      <React.Fragment key={`${line}-${lineIndex}`}>
        {lineIndex > 0 && <br />}
        {/^\s*-\s+/.test(line) ? <span className="inline-block pl-2">&bull; {parts}</span> : parts}
      </React.Fragment>
    );
  });
}

export default function ChatBot() {
  const appContext = useApp() || {};
  const cart = appContext.cart || [];
  const addToCart = appContext.addToCart || (() => {});
  const setCartOpen = appContext.setCartOpen || (() => {});
  const tableOrderContext = appContext.tableOrderContext;

  const [isOpen, setIsOpen] = useState(false);
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [quickChips, setQuickChips] = useState<string[]>(DEFAULT_QUICK_CHIPS);
  const [hasActiveAlert, setHasActiveAlert] = useState(false);

  const [messages, setMessages] = useState<ChatMessage[]>(() => {
    try {
      const raw = sessionStorage.getItem(SESSION_KEY);
      return raw ? JSON.parse(raw) : [];
    } catch (err) {
      console.error("Failed to restore chat session:", err);
      return [];
    }
  });

  const sessionId = useMemo(() => uuid(), []);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const speechRef = useRef<any>(null);

  // Auto-scroll on new tokens
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isStreaming]);

  // Persist messages in session
  useEffect(() => {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(messages));
  }, [messages]);

  // Fetch dynamic recommendation chips
  useEffect(() => {
    let isMounted = true;
    const fetchRecommendations = async () => {
      try {
        const res = await fetch(apiUrl("/api/chat/recommendations?limit=3"));
        if (res.ok) {
          const data = await res.json();
          if (isMounted && data.recommendations && data.recommendations.length > 0) {
            const dynamicChips = data.recommendations.map((r: any) => `Add ${r.name}`);
            setQuickChips((prev) => Array.from(new Set([...dynamicChips, ...prev])));
          }
        }
      } catch (err) {
        // Fall back to default chips
      }
    };
    fetchRecommendations();
    return () => {
      isMounted = false;
      abortRef.current?.abort();
    };
  }, []);

  const appendUser = (content: string) => {
    setMessages((prev) => [
      ...prev,
      {
        id: uuid(),
        role: "user",
        content,
        ts: new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }),
      },
    ]);
  };

  const appendAssistantShell = () => {
    const id = uuid();
    setMessages((prev) => [
      ...prev,
      {
        id,
        role: "assistant",
        content: "",
        streaming: true,
        ts: new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }),
      },
    ]);
    return id;
  };

  const updateAssistant = (
    id: string,
    chunk: string,
    done = false,
    staffAlert = false,
    cartActions?: CartAction[]
  ) => {
    setMessages((prev) =>
      prev.map((msg) =>
        msg.id === id
          ? {
              ...msg,
              content: `${msg.content}${chunk}`,
              streaming: !done,
              staffAlert: msg.staffAlert || staffAlert,
              cartActions: cartActions || msg.cartActions,
            }
          : msg
      )
    );
  };

  const toggleVoice = () => {
    if (typeof window === "undefined") return;
    const SpeechRecognition =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;

    if (!SpeechRecognition) {
      alert("Voice input is not supported in this browser.");
      return;
    }

    if (isListening && speechRef.current) {
      speechRef.current.stop();
      setIsListening(false);
      return;
    }

    try {
      const recognition = new SpeechRecognition();
      recognition.continuous = false;
      recognition.interimResults = false;
      recognition.lang = "en-IN";

      recognition.onstart = () => setIsListening(true);
      recognition.onend = () => setIsListening(false);
      recognition.onerror = () => setIsListening(false);
      recognition.onresult = (e: any) => {
        const transcript = e.results[0]?.[0]?.transcript;
        if (transcript) {
          setInput(transcript);
          sendMessage(transcript);
        }
      };

      speechRef.current = recognition;
      recognition.start();
    } catch (err) {
      setIsListening(false);
    }
  };

  const handleApplyCartAction = (action: CartAction) => {
    if (action.action === "ADD") {
      addToCart(
        {
          id: action.item_id || uuid(),
          name: action.name,
          price: action.price,
          is_veg: action.is_veg,
        },
        action.quantity
      );
    }
  };

  const sendMessage = async (preset?: string) => {
    const message = (preset ?? input).trim();
    if (!message || isStreaming) return;

    appendUser(message);
    setInput("");
    setIsStreaming(true);
    const assistantId = appendAssistantShell();
    const controller = new AbortController();
    abortRef.current = controller;

    // Cart and Table Context
    const activeCart = cart.map((c: any) => ({
      name: c.name,
      qty: c.qty || c.quantity || 1,
      price: c.price,
    }));
    const tableNo = tableOrderContext?.table?.table_number || undefined;

    try {
      const response = await fetch(apiUrl("/api/chat"), {
        method: "POST",
        credentials: "include",
        signal: controller.signal,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message,
          session_id: sessionId,
          conversation_history: messages.map((m) => ({
            role: m.role === "assistant" ? "assistant" : "user",
            content: m.content,
          })),
          cart: activeCart,
          table_no: tableNo,
          stream: true,
        }),
      });

      if (!response.ok || !response.body) {
        throw new Error("Chat unavailable");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        let splitIndex = buffer.indexOf("\n\n");

        while (splitIndex !== -1) {
          const rawEvent = buffer.slice(0, splitIndex).trim();
          buffer = buffer.slice(splitIndex + 2);

          if (rawEvent.startsWith("data:")) {
            const payload = rawEvent.replace(/^data:\s*/, "");
            try {
              const parsed = JSON.parse(payload);

              if (parsed.staff_alert) {
                setHasActiveAlert(true);
                updateAssistant(assistantId, "", false, true);
              }
              if (parsed.cart_actions && Array.isArray(parsed.cart_actions)) {
                updateAssistant(assistantId, "", false, false, parsed.cart_actions);
              }
              if (parsed.token) {
                updateAssistant(assistantId, parsed.token, false);
              }
              if (parsed.done) {
                updateAssistant(assistantId, "", true);
              }
              if (parsed.error) {
                updateAssistant(assistantId, `\n${parsed.message || "Chat failed."}`, true);
              }
            } catch (err) {
              console.error("Failed to parse chat response chunk:", err);
            }
          }
          splitIndex = buffer.indexOf("\n\n");
        }
      }

      updateAssistant(assistantId, "", true);
    } catch (err: any) {
      if (err.name !== "AbortError") {
        console.error("Failed to send chat message:", err);
        updateAssistant(
          assistantId,
          "Sorry, I couldn’t reach the server right now. Feel free to call us at +91 73861 85823!",
          true
        );
      }
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setIsStreaming(false);
    }
  };

  const isMobile = typeof window !== "undefined" && window.innerWidth < 640;

  return (
    <>
      {!isOpen && (
        <button
          onClick={() => setIsOpen(true)}
          className="fixed bottom-5 right-5 z-[1000] w-14 h-14 rounded-full bg-heritage-espresso text-white shadow-2xl flex items-center justify-center transition-transform hover:scale-105 active:scale-95 group"
          aria-label="Open chat with Jaya"
        >
          <span className="absolute -top-1 -right-1 w-3.5 h-3.5 bg-emerald-500 rounded-full border-2 border-white animate-pulse" />
          <MessageCircle size={22} className="group-hover:rotate-12 transition-transform duration-200" />
        </button>
      )}

      {isOpen && (
        <div
          className={`fixed z-[1000] ${
            isMobile ? "inset-0" : "bottom-5 right-5 w-[400px] h-[600px]"
          }`}
        >
          <div className="w-full h-full bg-white border border-heritage-espresso/10 shadow-2xl rounded-3xl flex flex-col overflow-hidden animate-in slide-in-from-bottom-6 duration-300">
            {/* Header */}
            <div className="px-4 py-3 bg-heritage-espresso text-white flex items-center justify-between shadow-md">
              <div className="flex items-center gap-2.5">
                <span className="text-xl">🍛</span>
                <div>
                  <div className="text-sm font-semibold flex items-center gap-1.5">
                    Jaya Concierge
                    <span className="px-1.5 py-0.2 text-[10px] bg-emerald-500/20 text-emerald-300 rounded font-normal">
                      Online
                    </span>
                  </div>
                  <div className="text-[11px] opacity-75">East Marredpally, Secunderabad</div>
                </div>
              </div>

              <div className="flex items-center gap-1">
                <button
                  onClick={() => {
                    setMessages([]);
                    sessionStorage.removeItem(SESSION_KEY);
                    setHasActiveAlert(false);
                  }}
                  className="p-1.5 rounded hover:bg-white/10 text-white/80 hover:text-white transition-colors"
                  aria-label="Clear chat"
                  title="Clear conversation"
                >
                  <Trash2 size={16} />
                </button>
                <button
                  onClick={() => {
                    abortRef.current?.abort();
                    setIsOpen(false);
                  }}
                  className="p-1.5 rounded hover:bg-white/10 text-white/80 hover:text-white transition-colors"
                  aria-label="Close chat"
                  title="Close"
                >
                  <X size={18} />
                </button>
              </div>
            </div>

            {/* Persistent Escalation Notification Bar */}
            {hasActiveAlert && (
              <div className="px-3 py-2 bg-amber-500 text-white text-xs flex items-center justify-between gap-2 shadow-inner">
                <div className="flex items-center gap-1.5 font-medium">
                  <AlertTriangle size={14} />
                  <span>Floor staff alerted to assist you directly.</span>
                </div>
                <a href="tel:+917386185823" className="underline font-bold text-[11px]">
                  Call Now
                </a>
              </div>
            )}

            {/* Chat Body */}
            <div className="flex-1 overflow-y-auto p-3.5 space-y-3 bg-[#FAF9F6]">
              {messages.length === 0 && (
                <div className="text-center py-4 space-y-3">
                  <div className="w-12 h-12 rounded-full bg-heritage-gold/20 text-heritage-gold-dark flex items-center justify-center mx-auto text-2xl">
                    🍛
                  </div>
                  <div className="text-xs text-heritage-espresso/80 font-medium">
                    Namaste! I'm Jaya. Need recommendations, ordering help, or Telugu/English guidance?
                  </div>
                  <div className="flex flex-wrap gap-1.5 justify-center pt-2">
                    {quickChips.map((chip) => (
                      <button
                        key={chip}
                        onClick={() => sendMessage(chip)}
                        className="px-2.5 py-1 rounded-full bg-white border border-heritage-espresso/15 text-xs text-heritage-espresso hover:bg-heritage-gold/10 hover:border-heritage-gold transition-colors"
                      >
                        {chip}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex flex-col ${
                    msg.role === "user" ? "items-end" : "items-start"
                  }`}
                >
                  <div
                    className={`${
                      msg.role === "user"
                        ? "bg-heritage-gold text-white"
                        : "bg-white text-heritage-espresso border border-heritage-espresso/10"
                    } max-w-[88%] rounded-2xl px-3.5 py-2.5 shadow-sm`}
                  >
                    {/* Staff Alert Badge */}
                    {msg.staffAlert && (
                      <div className="mb-2 p-2 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-start gap-2">
                        <AlertTriangle size={15} className="text-amber-600 mt-0.5 shrink-0" />
                        <div>
                          <div className="font-semibold text-amber-800">Counter Alert Dispatched</div>
                          <div>A team member has been notified. Counter hotline: <strong>+91 73861 85823</strong></div>
                        </div>
                      </div>
                    )}

                    <div className="text-sm leading-relaxed">{renderMarkdown(msg.content)}</div>

                    {/* Cart Actions Interactive Box */}
                    {msg.cartActions && msg.cartActions.length > 0 && (
                      <div className="mt-2.5 pt-2 border-t border-heritage-espresso/10 space-y-1.5">
                        <div className="text-[11px] font-semibold text-heritage-gold-dark flex items-center gap-1">
                          <CheckCircle2 size={12} /> Detected Menu Items:
                        </div>
                        {msg.cartActions.map((act, idx) => (
                          <div
                            key={idx}
                            className="bg-emerald-50 border border-emerald-200/80 rounded-xl p-2 flex items-center justify-between text-xs text-emerald-950"
                          >
                            <div>
                              <span className="font-semibold">{act.quantity}x {act.name}</span>
                              <span className="text-[11px] text-emerald-700 ml-1.5 font-medium">₹{act.price * act.quantity}</span>
                            </div>
                            <button
                              onClick={() => {
                                handleApplyCartAction(act);
                                setCartOpen(true);
                              }}
                              className="px-2 py-1 bg-emerald-600 text-white rounded-lg text-[11px] font-medium hover:bg-emerald-700 transition-colors flex items-center gap-1 shadow-sm"
                            >
                              <ShoppingBag size={11} /> Add to Cart
                            </button>
                          </div>
                        ))}
                      </div>
                    )}

                    <div className="mt-1 flex items-center justify-between gap-2 text-[10px] opacity-70">
                      <span>{msg.ts}</span>
                      {msg.role === "assistant" && (
                        <button
                          onClick={() => navigator.clipboard.writeText(msg.content)}
                          className="inline-flex items-center gap-1 hover:opacity-100"
                        >
                          <Copy size={11} /> Copy
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              ))}

              {isStreaming &&
                messages[messages.length - 1]?.role === "assistant" &&
                messages[messages.length - 1]?.content.length === 0 && (
                  <div className="flex justify-start">
                    <div className="bg-white border border-heritage-espresso/10 rounded-2xl px-3 py-2 text-sm shadow-sm">
                      <span className="inline-flex gap-1 text-heritage-espresso/60">
                        <span className="animate-pulse">•</span>
                        <span className="animate-pulse [animation-delay:150ms]">•</span>
                        <span className="animate-pulse [animation-delay:300ms]">•</span>
                      </span>
                    </div>
                  </div>
                )}

              <div ref={bottomRef} />
            </div>

            {/* Input Bar */}
            <div className="p-3 border-t border-heritage-espresso/10 bg-white">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={toggleVoice}
                  className={`w-9 h-9 rounded-full flex items-center justify-center transition-colors ${
                    isListening
                      ? "bg-red-500 text-white animate-pulse"
                      : "bg-heritage-espresso/5 text-heritage-espresso hover:bg-heritage-espresso/10"
                  }`}
                  aria-label={isListening ? "Stop listening" : "Voice input"}
                  title={isListening ? "Listening..." : "Click to speak"}
                >
                  {isListening ? <MicOff size={16} /> : <Mic size={16} />}
                </button>

                <textarea
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      sendMessage();
                    }
                  }}
                  className="flex-1 resize-none rounded-2xl border border-heritage-espresso/15 px-3 py-2 text-sm outline-none focus:border-heritage-gold transition-colors"
                  placeholder="Ask Jaya anything... (English / Telugu)"
                  rows={1}
                />

                <button
                  type="button"
                  onClick={() => sendMessage()}
                  disabled={isStreaming || !input.trim()}
                  className="w-9 h-9 rounded-full bg-heritage-espresso text-white flex items-center justify-center disabled:opacity-40 transition-transform active:scale-95 shadow-md"
                  aria-label="Send message"
                >
                  <Send size={15} />
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
