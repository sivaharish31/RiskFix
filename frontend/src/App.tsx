
import { useEffect, useRef, useState, useCallback, type FormEvent } from "react";
import { AnimatePresence, motion, useInView } from "framer-motion";
import {
  Activity, AlertTriangle, ArrowLeft, ArrowUpRight, Bot, Brain, Check,
  ChevronRight, CircleHelp, Clock3, Database, FileSearch,
  FileText, LayoutDashboard, LockKeyhole, Menu,
  MoreHorizontal, Plus, RefreshCw, Search, Send, Shield,
  ShieldAlert, ShieldCheck, Sparkles, TrendingUp, Upload, X
} from "lucide-react";
import { RiskShield3D } from "./components/RiskShield3D";
import { SceneBackground } from "./components/SceneBackground";
import { LandingPage } from "./components/LandingPage";
import "./App.css";

// Set VITE_API_URL at build time to point a deployed frontend at a deployed backend
// (Cloudflare Pages / Vercel: add it as an environment variable). Unset, it falls
// back to the local backend, so `npm run dev` keeps working with no setup.
const API = import.meta.env.VITE_API_URL ?? "http://localhost:8080";

/* ─── Types matching the frozen API contract ─── */

type Finding = {
  id: number;
  code: string;
  title: string;
  description: string;
  severity: string;
  status: string;
  auditYear: number;
  controlCode: string;
  sourceDocumentId?: number;
  demoData?: boolean;
};

type DocumentItem = {
  id: number;
  filename: string;
  status: string;
  uploadedAt?: string;
  pageCount?: number;
  demoData?: boolean;
};

type Control = {
  id: number;
  code: string;
  name: string;
  status: string;
  evidenceStatus?: string;
  lastReviewedAt?: string;
  demoData?: boolean;
};

type MemoryItem = {
  id: string;
  text: string;
  type?: string;
  createdAt: string;
  sourceDocument?: string;
  tags?: string[];
};

type Message = {
  role: "user" | "assistant";
  content: string;
  memoriesUsed?: MemoryItem[];
};

/* ─── Nexora demo data (from API contract shared demo dataset) ─── */

const demoFindings: Finding[] = [
  {
    id: 1,
    code: "FIND-001",
    title: "Inconsistent privileged access reviews",
    description: "Privileged access reviews were not performed consistently during the 2024 audit period, leaving some accounts without timely review.",
    severity: "HIGH",
    status: "REMEDIATED",
    auditYear: 2024,
    controlCode: "AC-01",
    demoData: true
  },
  {
    id: 2,
    code: "FIND-002",
    title: "Missing backup restoration evidence",
    description: "The backup restoration procedure was not documented with evidence of successful test restorations during the audit period.",
    severity: "HIGH",
    status: "IN_PROGRESS",
    auditYear: 2024,
    controlCode: "BR-04",
    demoData: true
  },
  {
    id: 3,
    code: "FIND-003",
    title: "Incomplete data retention documentation",
    description: "Data retention policies lack complete documentation and management approval for the 2024 audit period.",
    severity: "MEDIUM",
    status: "IN_PROGRESS",
    auditYear: 2024,
    controlCode: "DR-02",
    demoData: true
  }
];

const demoDocuments: DocumentItem[] = [
  { id: 1, filename: "nexora-audit-2024.pdf",          status: "PROCESSED",  uploadedAt: "2026-12-17T10:00:00Z", pageCount: 42, demoData: true },
  { id: 2, filename: "nexora-access-controls-2024.pdf", status: "PROCESSED",  uploadedAt: "2026-12-17T10:05:00Z", pageCount: 18, demoData: true },
  { id: 3, filename: "nexora-backup-evidence-2024.pdf", status: "PROCESSING", uploadedAt: "2026-12-17T10:10:00Z", pageCount: 8,  demoData: true }
];

const demoControls: Control[] = [
  {
    id: 1,
    code: "AC-01",
    name: "Privileged Access Review",
    status: "ACTIVE",
    evidenceStatus: "VERIFIED",
    lastReviewedAt: "2026-10-01T00:00:00Z",
    demoData: true
  },
  {
    id: 2,
    code: "BR-04",
    name: "Backup Restoration Testing",
    status: "ACTIVE",
    evidenceStatus: "PENDING_VERIFICATION",
    lastReviewedAt: "2026-09-15T00:00:00Z",
    demoData: true
  },
  {
    id: 3,
    code: "DR-02",
    name: "Data Retention Policy",
    status: "NEEDS_REVIEW",
    evidenceStatus: "MISSING",
    lastReviewedAt: "2026-06-01T00:00:00Z",
    demoData: true
  }
];

const navigation = [
  { id: "overview",   label: "Overview",      icon: LayoutDashboard },
  { id: "documents",  label: "Documents",      icon: FileText        },
  { id: "findings",   label: "Risk findings",  icon: ShieldAlert     },
  { id: "controls",   label: "Controls",       icon: ShieldCheck     },
  { id: "assistant",  label: "AI assistant",   icon: Bot             },
  { id: "memory",     label: "Risk memory",    icon: Database        }
];

/* ─── Animation variants ─── */
const pageVariants = {
  hidden:  { opacity: 0, y: 14 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.3, ease: "easeOut" as const } },
  exit:    { opacity: 0, y: -8, transition: { duration: 0.18, ease: "easeIn" as const } }
};

const staggerContainer = {
  hidden:  {},
  visible: { transition: { staggerChildren: 0.07, delayChildren: 0.05 } }
};

const fadeUp = {
  hidden:  { opacity: 0, y: 16 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.35, ease: "easeOut" as const } }
};

/* ─── Count-up hook ─── */
function useCountUp(target: number, duration = 900, trigger = true) {
  const [count, setCount] = useState(0);
  useEffect(() => {
    if (!trigger) return;
    let start: number | null = null;
    const step = (ts: number) => {
      if (!start) start = ts;
      const progress = Math.min((ts - start) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      setCount(Math.round(target * eased));
      if (progress < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }, [target, duration, trigger]);
  return count;
}

function App() {
  const [page, setPage] = useState("overview");
  const [mobileNav, setMobileNav] = useState(false);
  const [findings, setFindings] = useState<Finding[]>([]);
const [documents, setDocuments] = useState<DocumentItem[]>([]);
const [controls, setControls] = useState<Control[]>([]);
const [dataMode, setDataMode] = useState<"loading" | "api" | "demo">("loading");
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content: "Hello! I'm your RiskFix AI assistant. Ask me about audit findings, compliance risks, documents, or recommended actions."
    }
  ]);
  const [question, setQuestion] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");
  const [memoryItems, setMemoryItems] = useState<MemoryItem[]>([]);
  const [overviewLoaded, setOverviewLoaded] = useState(false);
  const [mode, setMode] = useState<"landing" | "app">("landing");
  const fileRef = useRef<HTMLInputElement>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);

  const navRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const [indicatorStyle, setIndicatorStyle] = useState({ top: 0, height: 44 });

  useEffect(() => {
    const el = navRefs.current[page];
    if (el) setIndicatorStyle({ top: el.offsetTop, height: el.offsetHeight });
  }, [page]);

  /* Shared refetch — called on boot and after a successful upload */
    const refetchData = useCallback(async () => {
    try {
      const responses = await Promise.all([
        fetch(`${API}/api/findings`),
        fetch(`${API}/api/documents`),
        fetch(`${API}/api/controls`),
        fetch(`${API}/api/memory/recent?limit=20`)
      ]);

      if (responses.some(response => !response.ok)) {
        throw new Error("One or more API requests failed");
      }

      const [f, d, c, m] = await Promise.all(
        responses.map(response => response.json())
      );

      setFindings(Array.isArray(f) ? f : f.findings ?? []);
      setDocuments(Array.isArray(d) ? d : d.documents ?? []);
      setControls(Array.isArray(c) ? c : c.controls ?? []);
      setMemoryItems(Array.isArray(m) ? m : m.memories ?? []);

      setDataMode("api");
    } catch {
      setFindings(demoFindings);
      setDocuments(demoDocuments);
      setControls(demoControls);
      setMemoryItems([]);
      setDataMode("demo");
    }
  }, []);

  useEffect(() => {
    refetchData();
  }, [refetchData]);

  useEffect(() => {
  refetchData();
}, [refetchData]);
  useEffect(() => {
    if (page === "overview") setOverviewLoaded(true);
  }, [page]);

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [mode]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  function showNotice(message: string) {
    setNotice(message);
    window.setTimeout(() => setNotice(""), 3500);
  }

  async function uploadFile(file: File) {
    const formData = new FormData();
    formData.append("file", file);

    setLoading(true);
    try {
      const response = await fetch(`${API}/api/documents/upload`, {
        method: "POST",
        body: formData
      });

      if (!response.ok) throw new Error("Upload failed");

      const result = await response.json();
      /* API contract: upload returns { documentId, filename, status, findingsExtracted } */
      setDocuments(prev => [
        {
          id: result.documentId ?? Date.now(),
          filename: result.filename ?? file.name,
          status: result.status ?? "UPLOADED"
        },
        ...prev
      ]);

      /* Refetch findings, controls and memory so extracted data appears immediately */
      await refetchData();

      const extracted: number = result.findingsExtracted ?? 0;
      showNotice(
        extracted > 0
          ? `Document uploaded. ${extracted} finding${extracted !== 1 ? "s" : ""} extracted.`
          : "Document uploaded successfully."
      );
    } catch {
      setDocuments(prev => [
        { id: Date.now(), filename: file.name, status: "Demo upload" },
        ...prev
      ]);
      showNotice("Backend unavailable. Added document in demo mode.");
    } finally {
      setLoading(false);
    }
  }

  async function sendMessage(event: FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (!text || loading) return;

    setMessages(prev => [...prev, { role: "user", content: text }]);
    setQuestion("");
    setLoading(true);

    try {
      const response = await fetch(`${API}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: text })
      });

      if (!response.ok) throw new Error("Chat request failed");
      const data = await response.json();
      /* API contract: ChatResponse { answer, usedMemory, memoriesUsed, records, latencyMs } */
      const answer: string = data.answer ?? "I couldn't find a response.";
      const memoriesUsed: MemoryItem[] = Array.isArray(data.memoriesUsed) ? data.memoriesUsed : [];
      setMessages(prev => [...prev, { role: "assistant", content: answer, memoriesUsed }]);
    } catch {
      setMessages(prev => [
        ...prev,
        {
          role: "assistant",
          content: "The AI backend is not connected yet. Once the RiskFix backend is running, I can analyse your audit documents and answer questions about detected risks."
        }
      ]);
    } finally {
      setLoading(false);
    }
  }

  /* openRisks: statuses from API contract are OPEN | IN_PROGRESS | REMEDIATED | VERIFIED */
  const openRisks = findings.filter(
    item => item.status === "OPEN" || item.status === "IN_PROGRESS"
  ).length;

  const highRisks = findings.filter(
    item => item.severity === "HIGH" || item.severity === "CRITICAL"
  ).length;

  const filteredFindings = findings.filter(item =>
    `${item.title} ${item.description} ${item.severity} ${item.code}`
      .toLowerCase().includes(search.toLowerCase())
  );

  const filteredDocuments = documents.filter(item =>
    item.filename.toLowerCase().includes(search.toLowerCase())
  );

  function navigate(id: string) {
    setPage(id);
    setMobileNav(false);
    setSearch("");
  }

  function renderOverview() {
    return (
      <motion.div variants={staggerContainer} initial="hidden" animate="visible">
        {/* Cinematic hero */}
        <motion.div variants={fadeUp} className="hero-row">
          <div className="hero-eyebrow">RISKFIX · AUDIT INTELLIGENCE PLATFORM</div>
          <h1 className="hero-title">
            Turn audit evidence<br />
            <span>into action.</span>
          </h1>
          <p className="hero-sub">
            AI-assisted risk discovery, persistent memory and explainable controls — built for modern audit and compliance teams.
          </p>
          <div className="hero-actions">
            <button className="primary-btn" onClick={() => fileRef.current?.click()}>
              <Plus size={16} /> Upload evidence
            </button>
            <button className="ghost-btn" onClick={() => navigate("findings")}>
              View risk findings <ArrowUpRight size={15} />
            </button>
          </div>
          <div className="hero-scroll-cue">
            <ChevronRight size={12} style={{ transform: "rotate(90deg)" }} />
            Scroll to explore
          </div>
        </motion.div>

        <div className="overview-grid">
          <div className="overview-left">
            <motion.div variants={fadeUp} className="stats-grid">
              <AnimatedStatCard icon={<FileText />} label="Documents" value={documents.length} note="In your workspace" trigger={overviewLoaded} />
              <AnimatedStatCard icon={<AlertTriangle />} label="Open findings" value={openRisks} note="Require attention" trigger={overviewLoaded} />
              <AnimatedStatCard icon={<ShieldAlert />} label="High-risk items" value={highRisks} note="Priority review" trigger={overviewLoaded} />
              <AnimatedStatCard icon={<ShieldCheck />} label="Active controls" value={controls.filter(c => c.status === "ACTIVE").length} note="Monitoring enabled" trigger={overviewLoaded} />
            </motion.div>

            <motion.section variants={fadeUp} className="panel findings-panel">
              <div className="panel-heading">
                <div>
                  <div className="eyebrow">PRIORITY QUEUE</div>
                  <h2>Recent risk findings</h2>
                </div>
                <button className="text-btn" onClick={() => navigate("findings")}>View all <ArrowUpRight size={15} /></button>
              </div>
              <div className="finding-list">
                {findings.slice(0, 4).map((item, i) => (
                  <motion.div
                    key={item.id}
                    initial={{ opacity: 0, x: -10 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: 0.15 + i * 0.07, duration: 0.3 }}
                  >
                    <FindingRow item={item} />
                  </motion.div>
                ))}
              </div>
            </motion.section>
          </div>

          <div className="overview-right">
            <motion.div variants={fadeUp} className="shield-panel" aria-label="Interactive risk shield visualisation">
              <div className="shield-canvas-wrap">
                <RiskShield3D highRisks={highRisks} openRisks={openRisks} />
              </div>
              <div className="shield-legend">
                {highRisks > 0 ? (
                  <span className="shield-status-high">
                    <span className="risk-pulse" />{highRisks} HIGH RISK
                  </span>
                ) : (
                  <span className="shield-status-clear">ALL CLEAR</span>
                )}
                <span className="shield-label">RISK POSTURE</span>
              </div>
            </motion.div>

            <motion.section variants={fadeUp} className="panel status-panel">
              <div className="panel-heading">
                <div>
                  <div className="eyebrow">SYSTEM STATUS</div>
                  <h2>RiskFix monitor</h2>
                </div>
                <Activity size={19} />
              </div>
              <div className="connection-status">
                <span className={`status-dot ${dataMode === "api" ? "online" : "offline"}`} />
<div>
  <strong>
    {dataMode === "loading"
      ? "Loading workspace..."
      : dataMode === "api"
        ? "Backend connected"
        : "Demo mode active"}
  </strong>
  <p>
    {dataMode === "loading"
      ? "Fetching workspace data."
      : dataMode === "api"
        ? "Showing live workspace data."
        : "Showing sample workspace data."}
  </p>
</div>
              </div>
              <div className="mini-metric">
                <span>Risk controls</span>
                <strong>{controls.length} configured</strong>
              </div>
              <div className="mini-metric">
                <span>Documents reviewed</span>
                <strong>{documents.length} available</strong>
              </div>
              <button className="secondary-btn full-btn" onClick={() => navigate("controls")}>
                Explore controls <ChevronRight size={16} />
              </button>
            </motion.section>
          </div>
        </div>

        <motion.section variants={fadeUp} className="panel bottom-panel">
          <div className="panel-heading">
            <div>
              <div className="eyebrow">YOUR WORKSPACE</div>
              <h2>Move from detection to action</h2>
            </div>
            <Sparkles size={20} />
          </div>
          <div className="action-grid">
            <ActionCard icon={<Upload />} title="Upload evidence" description="Bring reports and records into your workspace." onClick={() => fileRef.current?.click()} />
            <ActionCard icon={<Brain />} title="Ask RiskFix AI" description="Explore risks and get contextual explanations." onClick={() => navigate("assistant")} />
            <ActionCard icon={<ShieldCheck />} title="Review controls" description="Check the safeguards protecting your organisation." onClick={() => navigate("controls")} />
          </div>
        </motion.section>
      </motion.div>
    );
  }

  function renderDocuments() {
    return (
      <motion.div variants={staggerContainer} initial="hidden" animate="visible">
        <motion.div variants={fadeUp}>
          <PageHeader
            eyebrow="EVIDENCE LIBRARY"
            title="Documents"
            description="Manage the files used for audit and risk analysis."
            action={<button className="primary-btn" onClick={() => fileRef.current?.click()}><Upload size={16} /> Upload file</button>}
          />
        </motion.div>
        <motion.div variants={fadeUp} className="toolbar">
          <div className="search-box"><Search size={17} /><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search documents..." /></div>
          <span className="muted small-text">{filteredDocuments.length} documents</span>
        </motion.div>
        <motion.section variants={fadeUp} className="panel">
          <div className="table-wrap">
            <table>
              <thead><tr><th>DOCUMENT</th><th>DOCUMENT ID</th><th>STATUS</th><th>ACTION</th></tr></thead>
              <tbody>
                {filteredDocuments.map((doc, i) => (
                  <motion.tr
                    key={doc.id}
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    transition={{ delay: i * 0.05 }}
                  >
                    <td><div className="file-name"><FileText size={18} /><strong>{doc.filename}</strong></div></td>
                    <td className="muted">{doc.id}</td>
                    <td><StatusPill value={doc.status} /></td>
                    <td><button className="icon-btn" title="Document details"><MoreHorizontal size={18} /></button></td>
                  </motion.tr>
                ))}
              </tbody>
            </table>
            {filteredDocuments.length === 0 && <EmptyState text="No matching documents found." />}
          </div>
        </motion.section>
        <input ref={fileRef} type="file" hidden onChange={e => {
          const file = e.target.files?.[0];
          if (file) uploadFile(file);
          e.target.value = "";
        }} />
      </motion.div>
    );
  }

  function renderFindings() {
    return (
      <motion.div variants={staggerContainer} initial="hidden" animate="visible">
        <motion.div variants={fadeUp}>
          <PageHeader eyebrow="RISK REGISTER" title="Risk findings" description="Review, investigate, and track issues identified in your documents." />
        </motion.div>
        <motion.div variants={fadeUp} className="toolbar">
          <div className="search-box"><Search size={17} /><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search findings..." /></div>
          <span className="muted small-text">{filteredFindings.length} findings</span>
        </motion.div>
        <div className="finding-cards">
          {filteredFindings.map((item, i) => (
            <motion.section
              className="panel finding-card"
              key={item.id}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.08, duration: 0.35, ease: "easeOut" as const }}
            >
              <div className="finding-card-top">
                <span className="eyebrow">{item.code}</span>
                <SeverityPill value={item.severity} />
              </div>
              <h3>{item.title}</h3>
              <p className="muted">{item.description}</p>
              <div className="finding-card-bottom">
                <span><FileText size={14} /> {item.controlCode} · {item.auditYear}</span>
                <StatusPill value={item.status} />
              </div>
            </motion.section>
          ))}
          {filteredFindings.length === 0 && <EmptyState text="No matching findings found." />}
        </div>
      </motion.div>
    );
  }

  function renderControls() {
    return (
      <motion.div variants={staggerContainer} initial="hidden" animate="visible">
        <motion.div variants={fadeUp}>
          <PageHeader eyebrow="GOVERNANCE & SAFEGUARDS" title="Controls" description="A view of the policies and safeguards used to manage risk." />
        </motion.div>
        <motion.div variants={fadeUp} className="stats-grid compact-stats">
          <StatCard icon={<ShieldCheck />} label="Total controls" value={controls.length} note="Configured controls" />
          <StatCard icon={<Check />} label="Active" value={controls.filter(c => c.status === "ACTIVE").length} note="Currently enabled" />
          <StatCard icon={<Clock3 />} label="Needs review" value={controls.filter(c => c.status !== "ACTIVE").length} note="Requires attention" />
        </motion.div>
        <div className="control-grid">
          {controls.map((control, i) => (
            <motion.section
              className="panel control-card"
              key={control.id}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.08, duration: 0.35, ease: "easeOut" as const }}
            >
              <div className="control-icon"><ShieldCheck size={21} /></div>
              <div className="control-top">
                <span className="eyebrow">{control.code}</span>
                <StatusPill value={control.status} />
              </div>
              <h3>{control.name}</h3>
              {control.evidenceStatus && (
                <div className="control-evidence">
                  <span className="eyebrow">EVIDENCE</span>
                  <StatusPill value={control.evidenceStatus} />
                </div>
              )}
              {control.lastReviewedAt && (
                <div className="control-category">
                  Last reviewed: {new Date(control.lastReviewedAt).toLocaleDateString()}
                </div>
              )}
            </motion.section>
          ))}
        </div>
      </motion.div>
    );
  }

  function renderAssistant() {
    return (
      <motion.div variants={staggerContainer} initial="hidden" animate="visible">
        <motion.div variants={fadeUp}>
          <PageHeader eyebrow="INTELLIGENCE LAYER" title="AI assistant" description="Ask questions about audit risks, documents, and compliance." />
        </motion.div>
        <motion.section variants={fadeUp} className="panel chat-panel">
          <div className="chat-header">
            <div className="assistant-avatar"><Bot size={21} /></div>
            <div><strong>RiskFix Intelligence</strong><p className="muted">AI-powered audit assistant</p></div>
            <span className={`status-dot ${dataMode === "api" ? "online" : "offline"}`} />
          </div>
          <div className="chat-messages">
            <AnimatePresence initial={false}>
              {messages.map((message, index) => (
                <motion.div
                  className={`message ${message.role}`}
                  key={index}
                  initial={{ opacity: 0, y: 10, scale: 0.97 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  transition={{ duration: 0.25, ease: "easeOut" as const }}
                >
                  {message.role === "assistant" && <div className="message-avatar"><Sparkles size={15} /></div>}
                  <div className="message-content-wrap">
                    <div className="message-bubble">{message.content}</div>
                    {message.role === "assistant" &&
                      message.memoriesUsed &&
                      message.memoriesUsed.length > 0 && (
                        <div className="memories-used">
                          <div className="memories-label">
                            <Database size={11} />
                            {message.memoriesUsed.length} memory record{message.memoriesUsed.length !== 1 ? "s" : ""} used
                          </div>
                          {message.memoriesUsed.map(m => (
                            <div key={m.id} className="memory-ref">
                              <span className="memory-ref-id">{m.id}</span>
                              <span className="memory-ref-text">{m.text}</span>
                            </div>
                          ))}
                        </div>
                    )}
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>
            {loading && (
              <motion.div
                className="typing-indicator"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
              >
                <span>RiskFix is thinking</span>
                <span className="typing-dots">
                  <span /><span /><span />
                </span>
              </motion.div>
            )}
            <div ref={chatEndRef} />
          </div>
          <form className="chat-input" onSubmit={sendMessage}>
            <input value={question} onChange={e => setQuestion(e.target.value)} placeholder="Ask about a risk, document, or control..." />
            <button className="send-btn" type="submit" disabled={!question.trim() || loading}><Send size={17} /></button>
          </form>
          <div className="chat-footnote"><LockKeyhole size={12} /> Responses depend on the connected AI backend and available evidence.</div>
        </motion.section>
      </motion.div>
    );
  }

  function renderMemory() {
    return (
      <motion.div variants={staggerContainer} initial="hidden" animate="visible">
        <motion.div variants={fadeUp}>
          <PageHeader eyebrow="CONTINUOUS LEARNING" title="Risk memory" description="Explore the contextual knowledge retained from previous risk analysis." />
        </motion.div>
        <motion.section variants={fadeUp} className="panel memory-intro">
          <div className="memory-symbol"><Brain size={26} /></div>
          <div>
            <h2>Context that compounds</h2>
            <p className="muted">Risk memory helps preserve useful context across reviews, so recurring patterns and previous decisions can inform future analysis.</p>
          </div>
        </motion.section>
        <motion.div variants={fadeUp} className="stats-grid compact-stats">
          <StatCard icon={<Database />} label="Memory records" value={memoryItems.length} note="Available records" />
          <StatCard icon={<TrendingUp />} label="Risk findings" value={findings.length} note="Current workspace" />
          <StatCard icon={<FileSearch />} label="Evidence files" value={documents.length} note="Current documents" />
        </motion.div>
        <motion.section variants={fadeUp} className="panel">
          <div className="panel-heading">
            <div><div className="eyebrow">RECENT CONTEXT</div><h2>Recent memory records</h2></div>
            <Database size={19} />
          </div>
          {memoryItems.length > 0 ? (
            <div className="memory-list">
              {memoryItems.map((item, index) => (
                <motion.div
                  className="memory-item"
                  key={item.id}
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: index * 0.05 }}
                >
                  <div className="memory-dot" />
                  <div className="memory-item-body">
                    <strong>{item.text}</strong>
                    <p className="muted">{new Date(item.createdAt).toLocaleDateString()}</p>
                    {item.tags && item.tags.length > 0 && (
                      <div className="memory-tags">
                        {item.tags.map(tag => (
                          <span key={tag} className="memory-tag">{tag}</span>
                        ))}
                      </div>
                    )}
                  </div>
                </motion.div>
              ))}
            </div>
          ) : (
            <EmptyState text="No memory records are available yet. Records will appear here when the backend provides them." />
          )}
        </motion.section>
      </motion.div>
    );
  }

  return (
    <AnimatePresence mode="wait">
    {mode === "landing" ? (
      <motion.div
        key="landing"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        transition={{ duration: 0.35, ease: "easeOut" as const }}
        style={{ minHeight: "100vh" }}
      >
        <LandingPage onEnterDashboard={() => setMode("app")} />
      </motion.div>
    ) : (
    <motion.div
      key="app"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.4, ease: "easeOut" as const }}
    >
    <SceneBackground />
    <div className="app-shell">
      <aside className={`sidebar ${mobileNav ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-mark"><Shield size={21} /></div>
          <div><strong>riskfix<span>.</span></strong><small>INTELLIGENCE PLATFORM</small></div>
          <button className="mobile-close" onClick={() => setMobileNav(false)}><X size={19} /></button>
        </div>

        <div className="workspace-label">WORKSPACE</div>
        <div className="sidebar-nav-wrap">
          <motion.div
            className="nav-active-indicator"
            animate={{ top: indicatorStyle.top, height: indicatorStyle.height }}
            transition={{ type: "spring", stiffness: 350, damping: 30 }}
          />
          <nav>
            {navigation.map(item => {
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  ref={el => { navRefs.current[item.id] = el; }}
                  className={`nav-item ${page === item.id ? "active" : ""}`}
                  onClick={() => navigate(item.id)}
                >
                  <Icon size={18} />
                  <span>{item.label}</span>
                  {item.id === "findings" && <span className="nav-count">{openRisks}</span>}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="sidebar-bottom">
          <button className="home-link" onClick={() => setMode("landing")}>
            <ArrowLeft size={14} /> Landing
          </button>
          <div className="sidebar-help"><CircleHelp size={17} /><span>Risk intelligence workspace</span></div>
          <div className="profile">
            <div className="profile-avatar">RF</div>
            <div><strong>RiskFix workspace</strong><small>Administrator</small></div>
            <MoreHorizontal size={18} />
          </div>
        </div>
      </aside>

      {mobileNav && <div className="sidebar-overlay" onClick={() => setMobileNav(false)} />}

      <main className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button className="mobile-menu" onClick={() => setMobileNav(true)}><Menu size={20} /></button>
            <span className="breadcrumb">RiskFix <ChevronRight size={14} /> <strong>{navigation.find(n => n.id === page)?.label}</strong></span>
          </div>
          <div className="topbar-right">
            <div className="system-indicator">
  <span className={`status-dot ${dataMode === "api" ? "online" : "offline"}`} />
  {dataMode === "loading"
    ? "Loading workspace"
    : dataMode === "api"
      ? "System connected"
      : "Demo environment"}
</div>
            <button className="icon-btn" title="Refresh" onClick={() => window.location.reload()}><RefreshCw size={17} /></button>
            <div className="top-avatar">RF</div>
          </div>
        </header>

        <div className="page-content">
          <AnimatePresence mode="wait">
            <motion.div
              key={page}
              variants={pageVariants}
              initial="hidden"
              animate="visible"
              exit="exit"
            >
              {page === "overview"  && renderOverview()}
              {page === "documents" && renderDocuments()}
              {page === "findings"  && renderFindings()}
              {page === "controls"  && renderControls()}
              {page === "assistant" && renderAssistant()}
              {page === "memory"    && renderMemory()}
            </motion.div>
          </AnimatePresence>
        </div>

        <footer className="footer">
          <span>RISKFIX <span className="footer-dot">•</span> AUDIT INTELLIGENCE</span>
          <span>Built for clarity. Designed for control.</span>
        </footer>
      </main>

      <AnimatePresence>
        {notice && (
          <motion.div
            className="toast"
            initial={{ opacity: 0, y: 16, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.97 }}
            transition={{ duration: 0.25, ease: "easeOut" as const }}
          >
            <Check size={16} /> {notice}
          </motion.div>
        )}
      </AnimatePresence>

      <input ref={fileRef} type="file" hidden onChange={e => {
        const file = e.target.files?.[0];
        if (file) uploadFile(file);
        e.target.value = "";
      }} />
    </div>
    </motion.div>
    )}
    </AnimatePresence>
  );
}

function AnimatedStatCard({ icon, label, value, note, trigger }: { icon: React.ReactNode; label: string; value: number; note: string; trigger: boolean }) {
  const count = useCountUp(value, 800, trigger);
  return (
    <div className="panel stat-card">
      <div className="stat-top"><span>{label}</span><div className="stat-icon">{icon}</div></div>
      <div className="stat-value">{count}</div>
      <div className="stat-note">{note}</div>
    </div>
  );
}

function StatCard({ icon, label, value, note }: { icon: React.ReactNode; label: string; value: number; note: string }) {
  return (
    <div className="panel stat-card">
      <div className="stat-top"><span>{label}</span><div className="stat-icon">{icon}</div></div>
      <div className="stat-value">{value}</div>
      <div className="stat-note">{note}</div>
    </div>
  );
}

function PageHeader({ eyebrow, title, description, action }: { eyebrow: string; title: string; description: string; action?: React.ReactNode }) {
  return (
    <div className="welcome-row">
      <div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p className="muted">{description}</p></div>
      {action}
    </div>
  );
}

function FindingRow({ item }: { item: Finding }) {
  return (
    <div className="finding-row">
      <div className="finding-symbol"><AlertTriangle size={17} /></div>
      <div className="finding-info">
        <strong>{item.title}</strong>
        <p>{item.code} · {item.controlCode} · {item.auditYear}</p>
      </div>
      <SeverityPill value={item.severity} />
      <StatusPill value={item.status} />
      <ChevronRight size={16} className="row-chevron" />
    </div>
  );
}

function SeverityPill({ value }: { value: string }) {
  return <span className={`severity-pill ${value.toLowerCase()}`}>{value}</span>;
}

function StatusPill({ value }: { value: string }) {
  const cls = value.toLowerCase().replace(/[_\s]+/g, "-");
  return <span className={`status-pill ${cls}`}>{value}</span>;
}

function ActionCard({ icon, title, description, onClick }: { icon: React.ReactNode; title: string; description: string; onClick: () => void }) {
  return (
    <button className="action-card" onClick={onClick}>
      <div className="action-icon">{icon}</div>
      <strong>{title}</strong>
      <p>{description}</p>
      <ArrowUpRight size={16} className="action-arrow" />
    </button>
  );
}

function EmptyState({ text }: { text: string }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true });
  return (
    <motion.div
      ref={ref}
      className="empty-state"
      initial={{ opacity: 0 }}
      animate={inView ? { opacity: 1 } : {}}
      transition={{ duration: 0.4 }}
    >
      <FileSearch size={25} /><p>{text}</p>
    </motion.div>
  );
}

export default App;
