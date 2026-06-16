"use client";

import { useEffect, useState, useRef } from "react";
import { 
  MessageSquare, History, Shield, Trash2, Mic, MicOff, 
  FileText, Send, AlertTriangle, ExternalLink, Activity, Info, 
  Globe, User, Check, RefreshCw
} from "lucide-react";
import { useAuth } from "@/components/AuthWrapper";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { apiPost, apiGet, BACKEND } from "@/lib/api";
import { motion, AnimatePresence } from "framer-motion";

interface SourceCitation {
  fir_number: string;
  crime_type: string;
  location: string;
  year: number;
  relevance_score: number;
}

interface Message {
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  sources?: SourceCitation[];
  route_used?: string;
  language?: string;
  reasoning_steps?: any[];
  compliance_seal?: any;
}

const suggestions = [
  { text: "Who are the repeat offenders near Whitefield?", icon: "search_insights", label: "Repeat Offenders" },
  { text: "Burglary hotspots last 30 days in Bengaluru", icon: "local_fire_department", label: "Burglary Hotspots" },
  { text: "Analyze Syndicate Alpha network connections", icon: "hub", label: "Syndicate Links" },
];

export default function ChatPage() {
  const { user } = useAuth();
  const [sessionId, setSessionId] = useState<string>("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [selectedLanguage, setSelectedLanguage] = useState<string>("en"); // "en" or "kn"
  const [isListening, setIsListening] = useState(false);
  const [recentQueries, setRecentQueries] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [expandedTraces, setExpandedTraces] = useState<Record<number, boolean>>({});
  
  const scrollAreaRef = useRef<HTMLDivElement>(null);
  const recognitionRef = useRef<any>(null);

  // Initialize Session ID & Load History
  useEffect(() => {
    // Generate a consistent session ID or retrieve from localStorage
    let storedSession = localStorage.getItem("ksp_chat_session_id");
    if (!storedSession) {
      storedSession = `session_${Date.now()}`;
      localStorage.setItem("ksp_chat_session_id", storedSession);
    }
    setSessionId(storedSession);

    // Retrieve recent queries
    const storedQueries = localStorage.getItem("ksp_recent_queries");
    if (storedQueries) {
      try {
        setRecentQueries(JSON.parse(storedQueries));
      } catch (e) {
        console.error(e);
      }
    }
  }, []);

  // Fetch History when Session ID and User Token are available
  useEffect(() => {
    if (!sessionId || !user?.token) return;

    apiGet<{ history: any[] }>(`/api/chat/history/${sessionId}`, user.token)
      .then((data) => {
        if (data && data.history) {
          const formatted = data.history.map((m: any) => ({
            role: m.role,
            content: m.content,
            timestamp: m.timestamp || new Date().toISOString(),
            // Sources and routes aren't persisted in basic history array but can be empty lists
            sources: [],
          }));
          setMessages(formatted);
        }
      })
      .catch((err) => {
        console.error("Failed to load chat history:", err);
      });
  }, [sessionId, user]);

  // Scroll to bottom on new messages
  useEffect(() => {
    if (scrollAreaRef.current) {
      const scrollContainer = scrollAreaRef.current.querySelector('[data-radix-scroll-area-viewport]');
      if (scrollContainer) {
        scrollContainer.scrollTop = scrollContainer.scrollHeight;
      }
    }
  }, [messages, loading]);

  // Handle Send Message
  const sendMessage = async (textToSend: string) => {
    if (!textToSend.trim() || !user?.token || loading) return;

    setError(null);
    const userMsg: Message = {
      role: "user",
      content: textToSend,
      timestamp: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    // Add to recent queries
    const updatedQueries = [textToSend, ...recentQueries.filter((q) => q !== textToSend)].slice(0, 5);
    setRecentQueries(updatedQueries);
    localStorage.setItem("ksp_recent_queries", JSON.stringify(updatedQueries));

    try {
      const response = await apiPost<{
        query: string;
        session_id: string;
        language: string;
      }, {
        response: string;
        sources: SourceCitation[];
        route_used: string;
        language: string;
        reasoning_steps?: any[];
        compliance_seal?: any;
      }>(
        "/api/chat",
        {
          query: textToSend,
          session_id: sessionId,
          language: selectedLanguage,
        },
        user.token
      );

      const assistantMsg: Message = {
        role: "assistant",
        content: response.response,
        timestamp: new Date().toISOString(),
        sources: response.sources || [],
        route_used: response.route_used,
        language: response.language,
        reasoning_steps: response.reasoning_steps || [],
        compliance_seal: response.compliance_seal || null,
      };

      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      console.error("Chat API error:", err);
      setError(err instanceof Error ? err.message : "Failed to retrieve response from KSP-AI.");
      
      // Add error message to chat
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `⚠️ Error: ${err instanceof Error ? err.message : "Failed to retrieve response. Please verify the backend is online and healthy."}`,
          timestamp: new Date().toISOString(),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  // Clear Session History
  const handleClearHistory = async () => {
    if (!user?.token || !sessionId) return;
    if (!confirm("Are you sure you want to clear this session's conversation history?")) return;

    try {
      await fetch(`${BACKEND}/api/chat/history/${sessionId}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${user.token}` },
      });
      setMessages([]);
      setError(null);
    } catch (err) {
      console.error("Failed to clear chat history:", err);
      alert("Failed to clear session history.");
    }
  };

  // Export PDF
  const handleExportPDF = async () => {
    if (!user?.token || messages.length === 0) return;
    try {
      const response = await fetch(`${BACKEND}/api/chat/export-pdf`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${user.token}`,
        },
        body: JSON.stringify({
          session_id: sessionId,
          title: "KSP Crime Intelligence — Conversation Export",
        }),
      });

      if (!response.ok) {
        throw new Error(`Export failed: ${response.status}`);
      }

      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `ksp_chat_${sessionId}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error("PDF generation failed:", err);
      alert("PDF generation failed. Please try again.");
    }
  };

  // Speech-to-Text Voice Input
  const toggleListening = () => {
    if (isListening) {
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
      setIsListening(false);
      return;
    }

    if (typeof window !== "undefined") {
      const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
      if (SpeechRecognition) {
        const recognition = new SpeechRecognition();
        recognition.continuous = false;
        recognition.interimResults = false;
        recognition.lang = selectedLanguage === "kn" ? "kn-IN" : "en-IN";

        recognition.onstart = () => {
          setIsListening(true);
        };

        recognition.onresult = (event: any) => {
          const transcript = event.results[0][0].transcript;
          setInput((prev) => prev + (prev ? " " : "") + transcript);
        };

        recognition.onerror = (event: any) => {
          console.error("Speech recognition error:", event.error);
          setIsListening(false);
        };

        recognition.onend = () => {
          setIsListening(false);
        };

        recognitionRef.current = recognition;
        recognition.start();
      } else {
        alert("Speech recognition is not supported in this browser. Please use Chrome or Safari.");
      }
    }
  };

  // Contextual Insights calculation from latest assistant message
  const lastAssistantMsg = [...messages].reverse().find((m) => m.role === "assistant");
  const citations = lastAssistantMsg?.sources || [];
  
  // Calculate average relevance score of citations
  const avgRelevance = citations.length > 0 
    ? citations.reduce((sum, c) => sum + c.relevance_score, 0) / citations.length 
    : 0;

  // Derive threat level from relevance and query keywords
  const threatLevel = lastAssistantMsg 
    ? (avgRelevance * 100 > 75 ? "CRITICAL" : avgRelevance * 100 > 40 ? "HIGH" : avgRelevance * 100 > 15 ? "MEDIUM" : "LOW")
    : "LOW";

  const threatProgress = lastAssistantMsg
    ? Math.max(10, Math.min(100, Math.round(avgRelevance * 100)))
    : 0;

  return (
    <div className="h-screen flex p-3 gap-3 bg-[var(--surface)] overflow-hidden">
      
      {/* ── Left Panel: Chat Sessions & Suggestions ────────── */}
      <aside className="w-80 flex-shrink-0 flex flex-col gap-3 h-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] rounded-lg overflow-hidden p-3 shadow-sm">
        
        {/* Panel Header */}
        <div className="flex items-center justify-between border-b border-[var(--outline-variant)] pb-2.5">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-[var(--primary)]" />
            <span className="font-mono text-xs font-bold text-[var(--primary)] uppercase tracking-wider">Session Data</span>
          </div>
          {messages.length > 0 && (
            <Button variant="ghost" size="icon" className="h-7 w-7 text-[var(--error)] hover:bg-[var(--error-container)]" onClick={handleClearHistory} title="Clear session history">
              <Trash2 size={14} />
            </Button>
          )}
        </div>

        {/* Smart Suggestions */}
        <div className="space-y-2.5 mt-2">
          <span className="font-mono text-[10px] font-bold text-[var(--on-surface-variant)] uppercase tracking-wider block">Smart Suggestions</span>
          <div className="space-y-1.5">
            {suggestions.map((sug, idx) => (
              <button
                key={idx}
                onClick={() => setInput(sug.text)}
                className="w-full flex items-start gap-2 p-2 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-high)] hover:bg-[var(--accent)] hover:border-[var(--primary)] transition-all text-left text-xs group"
              >
                <MessageSquare className="h-3.5 w-3.5 mt-0.5 text-[var(--outline)] group-hover:text-[var(--primary)] shrink-0" />
                <span className="text-[var(--on-surface)] leading-relaxed">{sug.text}</span>
              </button>
            ))}
          </div>
        </div>

        <Separator className="my-2" />

        {/* Recent Queries */}
        <div className="flex-1 flex flex-col min-h-0 space-y-2">
          <span className="font-mono text-[10px] font-bold text-[var(--on-surface-variant)] uppercase tracking-wider block">Recent Queries</span>
          <ScrollArea className="flex-1">
            <div className="space-y-1.5 pr-2">
              {recentQueries.length === 0 ? (
                <div className="text-center py-8 text-[var(--outline)] text-xs font-medium">No recent queries.</div>
              ) : (
                recentQueries.map((q, idx) => (
                  <button
                    key={idx}
                    onClick={() => setInput(q)}
                    className="w-full text-left truncate p-2 rounded border border-dashed border-[var(--outline-variant)] hover:bg-[var(--accent)] hover:text-[var(--primary)] text-xs text-[var(--on-surface-variant)] transition-all font-mono"
                  >
                    &gt; {q}
                  </button>
                ))
              )}
            </div>
          </ScrollArea>
        </div>

        {/* Language Selection */}
        <div className="border-t border-[var(--outline-variant)] pt-3 flex items-center justify-between">
          <div className="flex items-center gap-1.5 text-xs text-[var(--on-surface-variant)]">
            <Globe size={13} />
            <span>AI Partner Language</span>
          </div>
          <div className="flex bg-[var(--surface-container-high)] border border-[var(--outline-variant)] rounded-lg p-0.5">
            <button
              onClick={() => setSelectedLanguage("en")}
              className={`px-2.5 py-1 text-[10px] font-bold rounded-md transition-all ${
                selectedLanguage === "en"
                  ? "bg-[var(--primary)] text-[var(--on-primary)]"
                  : "text-[var(--on-surface-variant)] hover:text-[var(--on-surface)]"
              }`}
            >
              EN
            </button>
            <button
              onClick={() => setSelectedLanguage("kn")}
              className={`px-2.5 py-1 text-[10px] font-bold rounded-md transition-all ${
                selectedLanguage === "kn"
                  ? "bg-[var(--primary)] text-[var(--on-primary)]"
                  : "text-[var(--on-surface-variant)] hover:text-[var(--on-surface)]"
              }`}
            >
              ಕನ್ನಡ
            </button>
          </div>
        </div>
      </aside>

      {/* ── Center Panel: Main Chat Area ────────────────── */}
      <main className="flex-1 flex flex-col border border-[var(--outline-variant)] bg-[var(--surface-container-low)] rounded-lg overflow-hidden shadow-sm relative">
        
        {/* Chat Header */}
        <header className="h-14 border-b border-[var(--outline-variant)] bg-[var(--surface-container)] flex items-center justify-between px-4 shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-[var(--primary-container)] flex items-center justify-center text-[var(--primary)]">
              <Shield size={16} />
            </div>
            <div>
              <h1 className="text-xs font-bold text-[var(--on-surface)] uppercase tracking-wider">KSP AI Intelligence Partner</h1>
              <p className="font-mono text-[8px] text-[var(--primary)] font-semibold tracking-widest mt-0.5">SECURE INTEL CORE ACTIVE</p>
            </div>
          </div>
          
          <div className="flex items-center gap-2">
            <div className="flex items-center gap-1.5 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-high)] px-2.5 py-1">
              <span className="status-dot h-2 w-2" />
              <span className="text-[10px] font-bold text-[var(--on-surface)] uppercase tracking-wider">AI Live</span>
            </div>
          </div>
        </header>

        {/* Chat Messages */}
        <div ref={scrollAreaRef} className="flex-1 overflow-hidden p-4">
          <ScrollArea className="h-full">
            <div className="space-y-4 pr-3 pb-4">
              
              {/* Connection Established Indicator */}
              <div className="flex justify-center">
                <span className="font-mono text-[9px] text-[var(--outline)] bg-[var(--surface-container-high)] px-3 py-1 rounded-full border border-[var(--outline-variant)] uppercase tracking-wider">
                  SYSTEM READY: SECURE_SOCKET_CHANNEL_01
                </span>
              </div>

              {messages.length === 0 && (
                <div className="flex flex-col items-center justify-center text-center py-12 px-6">
                  <div className="w-12 h-12 rounded-full bg-[var(--primary-container)] text-[var(--primary)] flex items-center justify-center mb-3">
                    <MessageSquare size={22} />
                  </div>
                  <h2 className="text-sm font-bold text-[var(--on-surface)]">How can I assist your investigation today?</h2>
                  <p className="text-xs text-[var(--on-surface-variant)] mt-1.5 max-w-sm leading-relaxed">
                    You can ask about repeat offenders, crime clusters, syndicate networks, or forecast crime types in Kannada or English.
                  </p>
                </div>
              )}

              {/* Message List */}
              <AnimatePresence initial={false}>
                {messages.map((m, idx) => (
                  <motion.div
                    key={idx}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.2 }}
                    className={`flex flex-col gap-1 w-full max-w-3xl ${m.role === "user" ? "ml-auto items-end" : "mr-auto items-start"}`}
                  >
                    {/* Header */}
                    <div className="flex items-center gap-2 text-[9px] font-mono text-[var(--outline)]">
                      {m.role === "user" ? (
                        <>
                          <span className="font-bold text-[var(--primary)]">INVESTIGATOR</span>
                          <span>[{m.timestamp.slice(11, 16)}]</span>
                        </>
                      ) : (
                        <>
                          <span className="font-bold text-[var(--ksp-green)]">KSP_AI_BOT</span>
                          <span>[{m.timestamp.slice(11, 16)}]</span>
                          {m.route_used && (
                            <Badge variant="secondary" className="text-[7px] py-0 px-1 bg-[var(--surface-container-high)] font-bold text-[var(--primary)] border-[var(--outline-variant)]">
                              ROUTE: {m.route_used.toUpperCase()}
                            </Badge>
                          )}
                        </>
                      )}
                    </div>

                    {/* Bubble */}
                    <div className={`p-3.5 rounded-lg text-xs leading-relaxed ${
                      m.role === "user"
                        ? "bg-[var(--primary-container)] border border-[rgba(36,84,166,0.15)] text-[var(--primary)] rounded-tr-none shadow-sm"
                        : "bg-[var(--surface-container-high)] border border-[var(--outline-variant)] text-[var(--on-surface)] rounded-tl-none shadow-sm relative overflow-hidden"
                    }`}>
                      {m.role === "assistant" && (
                        <div className="absolute left-0 top-0 bottom-0 w-1 bg-[var(--ksp-green)] rounded-l-lg" />
                      )}
                      <div className="whitespace-pre-wrap font-sans">{m.content}</div>

                      {/* Render Sources Inline if present */}
                      {m.sources && m.sources.length > 0 && (
                        <div className="mt-3.5 space-y-2 border-t border-[var(--outline-variant)] pt-2.5">
                          <div className="text-[9px] font-mono text-[var(--outline)] uppercase font-bold tracking-wider">Source Citations:</div>
                          <div className="flex flex-wrap gap-1.5">
                            {m.sources.map((src, sIdx) => (
                              <div
                                key={sIdx}
                                className="inline-flex items-center gap-1 text-[9px] font-mono px-2 py-0.5 rounded-full bg-[var(--surface-container-low)] border border-[var(--outline-variant)] text-[var(--primary)] hover:border-[var(--primary)] cursor-pointer"
                                title={`${src.crime_type} at ${src.location} (${src.year}) - relevance ${(src.relevance_score * 100).toFixed(1)}%`}
                              >
                                <span>{src.fir_number}</span>
                                <span className="opacity-60">({(src.relevance_score * 100).toFixed(0)}%)</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Render Explainability & Reasoning Path if present */}
                      {m.role === "assistant" && (m.reasoning_steps?.length || m.compliance_seal) && (
                        <div className="mt-3 pt-2.5 border-t border-[var(--outline-variant)]">
                          <button
                            type="button"
                            onClick={() => {
                              setExpandedTraces((prev) => ({
                                ...prev,
                                [idx]: !prev[idx],
                              }));
                            }}
                            className="inline-flex items-center gap-1.5 text-[9px] font-bold font-mono text-[var(--primary)] hover:text-[var(--primary-container)] transition-colors focus:outline-none"
                          >
                            <Activity size={10} className={expandedTraces[idx] ? "animate-pulse" : ""} />
                            <span>{expandedTraces[idx] ? "COLLAPSE EXPLAINABILITY TRACE" : "VIEW AI REASONING & COMPLIANCE SEAL"}</span>
                          </button>
                          
                          {expandedTraces[idx] && (
                            <div className="mt-3.5 space-y-3 p-3 rounded-lg bg-[var(--surface-container-low)] border border-[var(--outline-variant)]">
                              <div className="flex items-center justify-between border-b border-[var(--outline-variant)] pb-2 mb-2">
                                <span className="text-[9px] font-mono font-bold text-[var(--on-surface-variant)] uppercase tracking-wider">Reasoning Path</span>
                                <Badge className="text-[7px] font-bold bg-[var(--primary)] text-[var(--on-primary)] px-1.5 py-0">
                                  {m.route_used?.toUpperCase() || "HYBRID"} ROUTE
                                </Badge>
                              </div>
                              
                              <div className="space-y-3 font-sans">
                                {m.reasoning_steps && m.reasoning_steps.length > 0 ? (
                                  m.reasoning_steps.map((step: any, sIdx: number) => (
                                    <div key={sIdx} className="flex gap-2 text-[10px] items-start">
                                      <div className="w-1.5 h-1.5 rounded-full bg-[var(--primary)] mt-1.5 shrink-0" />
                                      <div className="flex-1">
                                        <span className="font-bold text-[var(--on-surface)] block">{step.title}</span>
                                        <p className="text-[var(--on-surface-variant)] mt-0.5 whitespace-pre-wrap leading-relaxed font-mono text-[9px]">
                                          {step.detail}
                                        </p>
                                      </div>
                                    </div>
                                  ))
                                ) : (
                                  <div className="text-[10px] text-[var(--outline)] italic">No reasoning steps captured.</div>
                                )}
                              </div>
                              
                              {m.compliance_seal && (
                                <div className="border-t border-[var(--outline-variant)] pt-2.5 mt-2.5">
                                  <div className="flex items-center justify-between gap-2 bg-[var(--surface-container-high)] p-2 rounded border border-[var(--outline-variant)]">
                                    <div>
                                      <span className="font-mono text-[8px] font-bold text-[var(--primary)] block uppercase tracking-wider">Accountability Audit Seal</span>
                                      <span className="font-mono text-[10px] font-extrabold text-[var(--on-surface)] block mt-0.5">
                                        {m.compliance_seal.seal_hash}
                                      </span>
                                    </div>
                                    <div className="flex flex-col items-end">
                                      <span className="inline-flex items-center gap-0.5 text-[8px] font-bold text-[var(--ksp-green)]">
                                        <Check size={8} className="stroke-[3]" /> SECURE GROUNDED
                                      </span>
                                      <span className="text-[7px] text-[var(--outline)] font-mono mt-0.5">
                                        {m.compliance_seal.timestamp?.slice(0, 19).replace('T', ' ')} UTC
                                      </span>
                                    </div>
                                  </div>
                                  
                                  <div className="grid grid-cols-2 gap-x-3 gap-y-1.5 mt-2 font-mono text-[8px] text-[var(--outline)]">
                                    <div>System: <span className="text-[var(--on-surface-variant)] font-semibold">{m.compliance_seal.system}</span></div>
                                    <div>Model: <span className="text-[var(--on-surface-variant)] font-semibold">{m.compliance_seal.model_version}</span></div>
                                    <div>Integrity: <span className="text-[var(--on-surface-variant)] font-semibold">{m.compliance_seal.integrity_mode}</span></div>
                                    <div>Officer Access: <span className="text-[var(--on-surface-variant)] font-semibold">{m.compliance_seal.agency}</span></div>
                                  </div>
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  </motion.div>
                ))}

                {/* Loading State */}
                {loading && (
                  <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    className="flex flex-col gap-1 w-full max-w-lg mr-auto items-start"
                  >
                    <div className="flex items-center gap-2 text-[9px] font-mono text-[var(--outline)]">
                      <span className="font-bold text-[var(--ksp-green)]">KSP_AI_BOT</span>
                      <RefreshCw size={10} className="animate-spin" />
                    </div>
                    <div className="p-3.5 bg-[var(--surface-container-high)] border border-[var(--outline-variant)] rounded-lg rounded-tl-none shadow-sm relative overflow-hidden flex items-center gap-2">
                      <div className="absolute left-0 top-0 bottom-0 w-1 bg-[var(--ksp-green)] rounded-l-lg animate-pulse" />
                      <span className="text-xs text-[var(--on-surface-variant)] animate-pulse">Analyzing FIR database & routing query...</span>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </ScrollArea>
        </div>

        {/* Input Footer */}
        <footer className="p-3 border-t border-[var(--outline-variant)] bg-[var(--surface-container)] shrink-0">
          <div className="relative flex items-center bg-[var(--surface-container-low)] border border-[var(--outline-variant)] focus-within:border-[var(--primary)] focus-within:ring-1 focus-within:ring-[var(--primary)] rounded-lg shadow-sm transition-all p-1">
            <span className="pl-2.5 text-[var(--primary)] font-mono text-sm select-none">&gt;</span>
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") sendMessage(input);
              }}
              disabled={loading}
              placeholder="Enter analysis command or investigator query..."
              className="w-full bg-transparent border-none text-xs text-[var(--on-surface)] focus:ring-0 placeholder-[var(--outline)] py-2.5 px-3 outline-none"
            />
            
            <div className="flex items-center gap-1">
              {/* Voice input */}
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={toggleListening}
                className={`h-8 w-8 transition-colors ${isListening ? "bg-[var(--error-container)] text-[var(--error)] animate-pulse" : "text-[var(--on-surface-variant)] hover:text-[var(--primary)]"}`}
                title={isListening ? "Stop voice listening" : "Start voice listening"}
              >
                {isListening ? <MicOff size={15} /> : <Mic size={15} />}
              </Button>

              {/* PDF export */}
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={handleExportPDF}
                disabled={messages.length === 0}
                className="h-8 w-8 text-[var(--on-surface-variant)] hover:text-[var(--primary)] disabled:opacity-40"
                title="Export conversation history to PDF"
              >
                <FileText size={15} />
              </Button>

              {/* Send button */}
              <Button
                type="button"
                variant="ksp"
                size="sm"
                onClick={() => sendMessage(input)}
                disabled={loading || !input.trim()}
                className="ml-1 h-8 text-[10px] font-bold uppercase tracking-wider"
              >
                <Send size={12} className="mr-1" /> Execute
              </Button>
            </div>
          </div>
        </footer>
      </main>

      {/* ── Right Panel: Contextual Insights ────────────── */}
      <aside className="w-80 flex-shrink-0 flex flex-col gap-3 h-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] rounded-lg overflow-hidden p-3 shadow-sm">
        
        {/* Panel Header */}
        <div className="flex items-center gap-2 border-b border-[var(--outline-variant)] pb-2.5 shrink-0">
          <Activity className="h-4 w-4 text-[var(--primary)]" />
          <span className="font-mono text-xs font-bold text-[var(--primary)] uppercase tracking-wider">Contextual Insights</span>
        </div>

        {/* Insight Content */}
        <div className="flex-1 flex flex-col gap-4 overflow-y-auto">
          
          {/* KPI Card 1: Matching Cases */}
          <div className="bg-[var(--surface-container)] border border-[var(--outline-variant)] p-3 rounded-lg shadow-sm relative overflow-hidden shrink-0">
            <div className="absolute top-0 right-0 p-2 opacity-5">
              <Activity className="text-4xl text-[var(--primary)]" />
            </div>
            <h3 className="font-mono text-[9px] font-bold text-[var(--on-surface-variant)] uppercase tracking-wider mb-2">Matching Citations</h3>
            <div className="flex items-end gap-2 mb-2">
              <span className="font-mono text-2xl font-bold text-[var(--on-surface)]">
                {citations.length}
              </span>
              {citations.length > 0 && (
                <span className="text-[10px] text-[var(--ksp-green)] font-bold flex items-center pb-1">
                  Verified
                </span>
              )}
            </div>
            <div className="h-1 w-full bg-[var(--surface-container-high)] rounded overflow-hidden">
              <div 
                className="h-full bg-[var(--primary)] transition-all duration-500" 
                style={{ width: `${Math.min(100, citations.length * 20)}%` }}
              />
            </div>
            <p className="text-[9px] text-[var(--outline)] mt-2 leading-relaxed">
              Based on local semantic vectors cached in Qdrant indices.
            </p>
          </div>

          {/* KPI Card 2: Key Evidence Links */}
          <div className="bg-[var(--surface-container)] border border-[var(--outline-variant)] p-3 rounded-lg shadow-sm flex-1 flex flex-col min-h-0">
            <h3 className="font-mono text-[9px] font-bold text-[var(--on-surface-variant)] uppercase tracking-wider mb-2 shrink-0">Key Evidence Links</h3>
            <ScrollArea className="flex-grow pr-1">
              <div className="space-y-1.5">
                {citations.length === 0 ? (
                  <div className="text-center py-12 text-[var(--outline)] text-xs font-medium">
                    <Info size={24} className="mx-auto mb-2 opacity-25" />
                    No active citations. Submit queries to link case evidence.
                  </div>
                ) : (
                  citations.map((src, idx) => (
                    <div 
                      key={idx} 
                      className="flex items-center justify-between p-2 bg-[var(--surface-container-high)] rounded-lg border border-[var(--outline-variant)] hover:border-[var(--primary)] transition-all group"
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span className="font-mono text-xs font-bold text-[var(--primary)]">{src.fir_number}</span>
                          <Badge className="text-[7px] py-0 px-1 font-bold bg-[var(--surface-container-low)] border-[var(--outline-variant)] text-[var(--on-surface-variant)]">
                            {src.year}
                          </Badge>
                        </div>
                        <div className="text-[10px] font-semibold text-[var(--on-surface)] truncate mt-1">{src.crime_type}</div>
                        <div className="text-[9px] text-[var(--outline)] truncate mt-0.5">{src.location}</div>
                      </div>
                      <ExternalLink size={12} className="text-[var(--outline)] group-hover:text-[var(--primary)] shrink-0 ml-2" />
                    </div>
                  ))
                )}
              </div>
            </ScrollArea>
          </div>

          {/* Threat Meter */}
          <div className="bg-[var(--surface-container)] border border-[var(--outline-variant)] p-3 rounded-lg shadow-sm shrink-0">
            <h3 className="font-mono text-[9px] font-bold text-[var(--on-surface-variant)] uppercase tracking-wider mb-2">Threat Level Assessed</h3>
            <div className="flex gap-1 h-2 mb-2">
              <div className={`flex-1 rounded-l transition-colors ${threatLevel !== "LOW" || lastAssistantMsg ? "bg-[var(--ksp-green)] opacity-85" : "bg-[var(--outline-variant)] opacity-30"}`} />
              <div className={`flex-1 transition-colors ${["MEDIUM", "HIGH", "CRITICAL"].includes(threatLevel) ? "bg-[var(--ksp-cyan)] opacity-85" : "bg-[var(--outline-variant)] opacity-30"}`} />
              <div className={`flex-1 transition-colors ${["HIGH", "CRITICAL"].includes(threatLevel) ? "bg-[var(--ksp-amber)] opacity-85" : "bg-[var(--outline-variant)] opacity-30"}`} />
              <div className={`flex-1 rounded-r transition-colors ${threatLevel === "CRITICAL" ? "bg-[var(--ksp-red)] opacity-85 shadow-[0_0_8px_rgba(180,35,24,0.4)]" : "bg-[var(--outline-variant)] opacity-30"}`} />
            </div>
            <div className="flex justify-between font-mono text-[8px] text-[var(--outline)] font-bold">
              <span>LOW</span>
              <span className={threatLevel === "CRITICAL" ? "text-[var(--error)] animate-pulse" : threatLevel === "HIGH" ? "text-[var(--ksp-amber)]" : "text-[var(--on-surface-variant)]"}>
                {lastAssistantMsg ? `${threatLevel} (${threatProgress}%)` : "NONE"}
              </span>
              <span>HIGH</span>
            </div>
          </div>

          {/* Transparency Audit Card */}
          <div className="bg-[var(--surface-container)] border border-[var(--outline-variant)] p-3 rounded-lg shadow-sm shrink-0">
            <h3 className="font-mono text-[9px] font-bold text-[var(--on-surface-variant)] uppercase tracking-wider mb-2">Transparency & Compliance</h3>
            <div className="space-y-2 text-[10px] leading-relaxed">
              <div className="flex items-center justify-between">
                <span className="text-[var(--outline)]">Security Standard:</span>
                <span className="font-mono font-bold text-[var(--on-surface)]">KSP-STD-2026-V2</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[var(--outline)]">Audit Logger:</span>
                <span className="font-mono font-bold text-[var(--ksp-green)] flex items-center gap-0.5">
                  <Check size={10} className="stroke-[3]" /> ACTIVE
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[var(--outline)]">Grounding DB:</span>
                <span className="font-mono font-bold text-[var(--primary)]">SQLite + Qdrant</span>
              </div>
              <Separator className="my-1.5" />
              <p className="text-[9px] text-[var(--outline)] leading-relaxed italic">
                AI responses verify evidence trails and maintain system accountability logs under State Police regulations.
              </p>
            </div>
          </div>

        </div>
      </aside>

    </div>
  );
}
