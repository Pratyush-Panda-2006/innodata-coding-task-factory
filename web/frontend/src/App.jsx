import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  CheckSquare,
  Download,
  FileCode2,
  FileText,
  FlaskConical,
  Play,
  RefreshCw,
  Terminal,
  X,
} from "lucide-react";

const CATEGORY_TAGS = {
  option_validation: "MUTUAL_EXCLUSION",
  param_type_coercion: "PARAM_TYPE",
  group_routing_hooks: "GROUP_HOOK",
  context_state_config: "CONTEXT_STATE",
  help_formatter_output: "HELP_FORMATTER",
};

function extractLeadSummary(instructionMd) {
  if (!instructionMd) return "";
  const lines = instructionMd
    .split("\n")
    .map((l) => l.trim())
    .filter((l) => l && !l.startsWith("#") && !l.startsWith("##"));
  return lines[0] || "";
}

function UnifiedDiffViewer({ patch }) {
  const lines = useMemo(() => (patch || "").split("\n"), [patch]);
  return (
    <div className="border border-[#111111] bg-[#F9F9F7] font-mono text-xs overflow-x-auto">
      {lines.map((line, idx) => {
        let rowCls = "text-[#111111] bg-[#F9F9F7]";
        if (line.startsWith("+") && !line.startsWith("+++")) {
          rowCls = "text-[#111111] bg-[#E5E5E0] font-semibold";
        } else if (line.startsWith("-") && !line.startsWith("---")) {
          rowCls = "text-[#CC0000] bg-[#F9F9F7] line-through decoration-[#CC0000]/60";
        } else if (line.startsWith("@@")) {
          rowCls = "text-[#CC0000] bg-[#E5E5E0]/50 font-semibold";
        } else if (
          line.startsWith("diff ") ||
          line.startsWith("index ") ||
          line.startsWith("---") ||
          line.startsWith("+++")
        ) {
          rowCls = "text-[#111111] bg-[#E5E5E0]/70 font-bold";
        }
        return (
          <div key={idx} className={`flex border-b border-[#E5E5E0] ${rowCls}`}>
            <span className="w-12 shrink-0 select-none border-r border-[#111111]/20 px-2 py-0.5 text-right text-[11px] text-[#111111]/60">
              {idx + 1}
            </span>
            <pre className="px-3 py-0.5 whitespace-pre">{line || " "}</pre>
          </div>
        );
      })}
    </div>
  );
}

function EditorialProse({ markdown }) {
  const blocks = useMemo(() => {
    return (markdown || "")
      .split("\n\n")
      .map((b) => b.trim())
      .filter(Boolean);
  }, [markdown]);

  let dropCapApplied = false;

  return (
    <div className="font-body text-[#111111] leading-relaxed space-y-4">
      {blocks.map((block, i) => {
        if (block.startsWith("# ")) {
          return (
            <h3
              key={i}
              className="font-serif text-3xl font-black tracking-tight border-b-2 border-[#111111] pb-2"
            >
              {block.slice(2)}
            </h3>
          );
        }
        if (block.startsWith("## ")) {
          return (
            <h4
              key={i}
              className="font-sans text-xs font-bold uppercase tracking-widest border-b border-[#111111] pt-3 pb-1"
            >
              {block.slice(3)}
            </h4>
          );
        }
        if (block.startsWith("1. ") || block.startsWith("- ")) {
          const items = block.split("\n");
          return (
            <ul key={i} className="space-y-1.5 pl-4 border-l-2 border-[#111111]">
              {items.map((item, idx) => (
                <li key={idx} className="text-sm">
                  {item.replace(/^(\d+\.\s+|-\s+)/, "")}
                </li>
              ))}
            </ul>
          );
        }
        const applyDrop = !dropCapApplied;
        dropCapApplied = true;
        return (
          <p
            key={i}
            className={`text-base ${applyDrop ? "editorial-drop-cap" : ""}`}
          >
            {block}
          </p>
        );
      })}
    </div>
  );
}

export default function App() {
  const [statusData, setStatusData] = useState(null);
  const [repoUrl, setRepoUrl] = useState("https://github.com/pallets/click");
  const [baseCommit, setBaseCommit] = useState(
    "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
  );
  const [taskCount, setTaskCount] = useState(5);
  const [provider, setProvider] = useState("builtin");
  const [selectedTaskId, setSelectedTaskId] = useState(null);
  const [activeTab, setActiveTab] = useState("instruction");
  const [exportNotice, setExportNotice] = useState("");
  const logEndRef = useRef(null);

  const fetchStatus = async () => {
    try {
      const res = await fetch("/api/status");
      if (!res.ok) return;
      const data = await res.json();
      setStatusData(data);
      if (data?.run?.repo_url) setRepoUrl(data.run.repo_url);
      if (data?.run?.base_commit) setBaseCommit(data.run.base_commit);
    } catch {
      // ignore transient poll errors
    }
  };

  useEffect(() => {
    fetchStatus();
    const timer = setInterval(fetchStatus, 1800);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [statusData?.run?.logs?.length]);

  const isRunning = Boolean(statusData?.is_running);
  const run = statusData?.run;
  const tasks = run?.tasks || [];
  const validations = run?.validations || [];
  const validationMap = useMemo(
    () => Object.fromEntries(validations.map((v) => [v.task_id, v])),
    [validations]
  );

  const selectedTask = useMemo(
    () => tasks.find((t) => t.task_id === selectedTaskId) || null,
    [tasks, selectedTaskId]
  );

  const passedCount = validations.filter((v) => v.status === "PASSED").length;
  const mutationCaughtCount = validations.filter(
    (v) => v.mutation_result?.passed
  ).length;
  const mutationRate =
    validations.length > 0
      ? `${Math.round((mutationCaughtCount / validations.length) * 100)}%`
      : "100%";

  const handleGenerate = async (e) => {
    e.preventDefault();
    setExportNotice("");
    await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        provider,
        prefer_docker: true,
        repo_url: repoUrl,
        base_commit: baseCommit,
        count: Number(taskCount) || 5,
      }),
    });
    fetchStatus();
  };

  const handleValidate = async () => {
    setExportNotice("");
    await fetch("/api/validate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider, prefer_docker: true }),
    });
    fetchStatus();
  };

  const handleExport = async () => {
    const res = await fetch("/api/export", { method: "POST" });
    if (res.ok) {
      const data = await res.json();
      setExportNotice(`EXPORTED: ${data.report_path} & ${data.summary_path}`);
    }
  };

  return (
    <div className="min-h-screen bg-[#F9F9F7] text-[#111111]">
      {/* Sticky Newspaper Masthead Header */}
      <header className="sticky top-0 z-40 bg-[#F9F9F7] border-b-4 border-[#111111]">
        <div className="max-w-screen-xl mx-auto px-4">
          {/* Top Metadata Bar */}
          <div className="flex flex-wrap items-center justify-between gap-2 py-2 border-b border-[#111111] font-mono text-[11px] uppercase tracking-widest">
            <span>
              VOL. 1.0 | TARGET: PALLETS/CLICK@8.5.1 | HARBOR ENGINE v0.25.x | TEAM THINKORY
            </span>
            <span className="flex items-center gap-2">
              <span
                className={`inline-block w-2.5 h-2.5 ${
                  statusData?.docker_available ? "bg-[#111111]" : "bg-[#CC0000]"
                }`}
              />
              {statusData?.docker_available
                ? "DOCKER DAEMON: ONLINE"
                : "DOCKER DAEMON: OFFLINE (LOCAL VERIFIER)"}
            </span>
          </div>

          {/* Center Broadsheet Title */}
          <div className="py-4 flex flex-col md:flex-row items-center justify-between gap-4">
            <div className="hidden lg:block font-mono text-[11px] uppercase tracking-widest border border-[#111111] px-2.5 py-1">
              EDITION: TRACK 1
            </div>

            <div className="text-center">
              <h1 className="font-serif text-4xl sm:text-5xl lg:text-7xl font-black tracking-tighter leading-[0.9] uppercase">
                THE TASK FACTORY CHRONICLE
              </h1>
              <p className="font-body italic text-sm mt-2 text-[#111111]/80">
                &ldquo;All the Tasks That&rsquo;s Fit to Ship&rdquo;
              </p>
            </div>

            <div className="flex items-center gap-2 border border-[#111111] px-3 py-1.5 font-mono text-xs uppercase tracking-widest">
              <span
                className={`inline-block w-3 h-3 ${
                  isRunning ? "bg-[#CC0000] animate-pulse" : "bg-[#111111]"
                }`}
              />
              <span className={isRunning ? "text-[#CC0000] font-bold" : "font-semibold"}>
                {isRunning ? "RUNNING" : run?.status?.toUpperCase() || "READY"}
              </span>
            </div>
          </div>
        </div>
      </header>

      {/* Breaking Pipeline Ticker Bar */}
      <div className="bg-[#111111] text-[#F9F9F7] border-b border-[#111111]">
        <div className="max-w-screen-xl mx-auto px-4 py-2 font-mono text-xs tracking-wider flex flex-wrap items-center gap-x-4 gap-y-1">
          <span className="bg-[#CC0000] text-[#F9F9F7] px-2 py-0.5 font-bold uppercase text-[10px] tracking-widest">
            WIRE
          </span>
          <span>
            TASKS GENERATED: {tasks.length}/{taskCount}
          </span>
          <span>•</span>
          <span>
            NOP BASELINE:{" "}
            {validations.length
              ? validations.every((v) => v.nop_reward === 0.0)
                ? "0.0"
                : "MIXED"
              : "0.0"}
          </span>
          <span>•</span>
          <span>
            ORACLE SCORE:{" "}
            {validations.length
              ? passedCount === validations.length
                ? "1.0"
                : `${passedCount}/${validations.length}`
              : "1.0"}
          </span>
          <span>•</span>
          <span>MUTATION CATCH RATE: {mutationRate}</span>
          <span>•</span>
          <span className="truncate">BASE COMMIT: {baseCommit}</span>
        </div>
      </div>

      <main className="max-w-screen-xl mx-auto px-4 py-6 space-y-8">
        {/* Asymmetric Control & Live Wire Desk */}
        <section className="grid grid-cols-1 lg:grid-cols-12 border-l border-t border-[#111111]">
          {/* Left 8 Columns: Pipeline Control Form */}
          <form
            onSubmit={handleGenerate}
            className="lg:col-span-8 border-r border-b border-[#111111] p-6 bg-[#F9F9F7] space-y-6"
          >
            <div className="flex items-center justify-between border-b border-[#111111] pb-3">
              <div>
                <p className="font-sans text-[11px] font-bold uppercase tracking-widest text-[#CC0000]">
                  DISPATCH DESK
                </p>
                <h2 className="font-serif text-2xl font-black tracking-tight">
                  Pipeline Configuration &amp; Execution
                </h2>
              </div>
              <Activity className="w-5 h-5 text-[#111111]" />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
              <div>
                <label className="block font-sans text-[11px] font-bold uppercase tracking-widest mb-1">
                  Target Repository
                </label>
                <input
                  type="text"
                  value={repoUrl}
                  onChange={(e) => setRepoUrl(e.target.value)}
                  className="w-full bg-transparent border-b-2 border-[#111111] py-1.5 font-mono text-xs focus:outline-none focus:border-[#CC0000]"
                />
              </div>

              <div>
                <label className="block font-sans text-[11px] font-bold uppercase tracking-widest mb-1">
                  Base Commit SHA (40-char)
                </label>
                <input
                  type="text"
                  value={baseCommit}
                  onChange={(e) => setBaseCommit(e.target.value)}
                  className="w-full bg-transparent border-b-2 border-[#111111] py-1.5 font-mono text-xs focus:outline-none focus:border-[#CC0000]"
                />
              </div>

              <div>
                <label className="block font-sans text-[11px] font-bold uppercase tracking-widest mb-1">
                  Task Count
                </label>
                <input
                  type="number"
                  min={1}
                  max={5}
                  value={taskCount}
                  onChange={(e) => setTaskCount(e.target.value)}
                  className="w-full bg-transparent border-b-2 border-[#111111] py-1.5 font-mono text-xs focus:outline-none focus:border-[#CC0000]"
                />
              </div>

              <div>
                <label className="block font-sans text-[11px] font-bold uppercase tracking-widest mb-1">
                  LLM Provider
                </label>
                <select
                  value={provider}
                  onChange={(e) => setProvider(e.target.value)}
                  className="w-full bg-[#F9F9F7] border-b-2 border-[#111111] py-1.5 font-mono text-xs focus:outline-none focus:border-[#CC0000]"
                >
                  <option value="builtin">builtin (Deterministic AST Blueprints)</option>
                  <option value="anthropic">anthropic (Claude)</option>
                  <option value="openai">openai (GPT-4o)</option>
                  <option value="gemini">gemini (Gemini 2.5 Pro)</option>
                </select>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-2">
              <button
                type="submit"
                disabled={isRunning}
                className="inline-flex items-center gap-2 bg-[#111111] text-[#F9F9F7] hover:bg-[#CC0000] disabled:opacity-50 px-5 py-3 font-sans text-xs font-bold uppercase tracking-widest transition-colors"
              >
                <Play className="w-3.5 h-3.5" />
                [ GENERATE &amp; VALIDATE {taskCount} HARBOR PACKAGES ]
              </button>

              <button
                type="button"
                onClick={handleValidate}
                disabled={isRunning}
                className="inline-flex items-center gap-2 border border-[#111111] bg-[#F9F9F7] hover:bg-neutral-100 disabled:opacity-50 px-4 py-3 font-sans text-xs font-bold uppercase tracking-widest"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                [ RE-VALIDATE ]
              </button>

              <button
                type="button"
                onClick={handleExport}
                className="inline-flex items-center gap-2 border border-[#111111] bg-[#F9F9F7] hover:bg-neutral-100 px-4 py-3 font-sans text-xs font-bold uppercase tracking-widest"
              >
                <Download className="w-3.5 h-3.5" />
                [ EXPORT VALIDATION EVIDENCE ]
              </button>
            </div>

            {exportNotice && (
              <div className="border border-[#111111] bg-[#E5E5E0] px-3 py-2 font-mono text-xs">
                {exportNotice}
              </div>
            )}
          </form>

          {/* Right 4 Columns: Live Terminal Wire */}
          <div className="lg:col-span-4 border-r border-b border-[#111111] bg-[#F9F9F7] flex flex-col">
            <div className="px-4 py-3 border-b border-[#111111] bg-[#E5E5E0] flex items-center justify-between">
              <span className="font-sans text-[11px] font-bold uppercase tracking-widest flex items-center gap-2">
                <Terminal className="w-3.5 h-3.5" />
                LIVE TERMINAL WIRE
              </span>
              <span className="font-mono text-[10px] uppercase">
                {run?.run_id || "IDLE"}
              </span>
            </div>
            <div className="p-4 font-mono text-[11px] leading-relaxed h-72 overflow-y-auto bg-[#F9F9F7] space-y-1">
              {(run?.logs || ["Waiting for pipeline dispatch..."]).map(
                (line, idx) => (
                  <div
                    key={idx}
                    className={
                      line.includes("ERROR") || line.includes("FAIL")
                        ? "text-[#CC0000] font-semibold"
                        : "text-[#111111]"
                    }
                  >
                    {line}
                  </div>
                )
              )}
              <div ref={logEndRef} />
            </div>
          </div>
        </section>

        {/* 5-Task Editorial Edition Grid */}
        <section className="space-y-4">
          <div className="flex items-end justify-between border-b-2 border-[#111111] pb-2">
            <div>
              <p className="font-sans text-[11px] font-bold uppercase tracking-widest text-[#CC0000]">
                FEATURE EDITION — PALLETS/CLICK 8.5.1
              </p>
              <h2 className="font-serif text-3xl font-black tracking-tight">
                Generated Harbor v0.25.x Task Dispatches
              </h2>
            </div>
            <span className="font-mono text-xs uppercase">
              CLICK ANY DISPATCH TO INSPECT
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 border-l border-t border-[#111111]">
            {tasks.map((task, idx) => {
              const v = validationMap[task.task_id];
              const catTag =
                CATEGORY_TAGS[task.category] || task.category.toUpperCase();
              const summary = extractLeadSummary(task.instruction_md);
              return (
                <article
                  key={task.task_id}
                  onClick={() => {
                    setSelectedTaskId(task.task_id);
                    setActiveTab("instruction");
                  }}
                  className="cursor-pointer border-r border-b border-[#111111] bg-[#F9F9F7] hover:bg-neutral-100 p-5 flex flex-col justify-between hard-shadow-hover"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2 border-b border-[#111111] pb-2 mb-3">
                      <span className="font-mono text-xs font-bold">
                        TASK {String(idx + 1).padStart(2, "0")}
                      </span>
                      <span className="font-mono text-[10px] font-bold uppercase tracking-widest border border-[#111111] px-2 py-0.5 bg-[#E5E5E0]">
                        {catTag}
                      </span>
                    </div>

                    <h3 className="font-serif text-xl font-bold leading-snug mb-3 hover:underline decoration-[#CC0000] decoration-2">
                      {task.title}
                    </h3>

                    <p className="font-body text-sm text-[#111111]/85 leading-relaxed editorial-drop-cap line-clamp-4">
                      {summary}
                    </p>
                  </div>

                  <div className="mt-5 pt-3 border-t border-[#111111] flex flex-wrap items-center justify-between gap-2 font-mono text-[11px]">
                    <div className="flex items-center gap-2">
                      <span className="px-2 py-0.5 border border-[#CC0000] text-[#CC0000] font-bold">
                        NOP: {v ? v.nop_reward.toFixed(1) : "0.0"}
                      </span>
                      <span className="px-2 py-0.5 bg-[#111111] text-[#F9F9F7] font-bold">
                        ORACLE: {v ? v.oracle_reward.toFixed(1) : "1.0"}
                      </span>
                    </div>
                    <span className="text-[#111111]/70">
                      F2P: {task.fail_to_pass?.length || 0}
                    </span>
                  </div>
                </article>
              );
            })}
          </div>
        </section>

        {/* Inverted Section — Automated Validation Matrix */}
        <section className="bg-[#111111] text-[#F9F9F7] border border-[#111111] p-6 space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-[#F9F9F7]/30 pb-4">
            <div>
              <p className="font-mono text-[11px] uppercase tracking-widest text-[#CC0000] font-bold">
                AUTOMATED VERIFICATION LEDGER
              </p>
              <h2 className="font-serif text-3xl font-black tracking-tight">
                Harbor v0.25.x Grading Matrix
              </h2>
            </div>
            <div className="flex flex-wrap gap-3">
              <a
                href="/api/evidence/summary"
                download="SUMMARY.md"
                className="inline-flex items-center gap-2 border border-[#F9F9F7] px-3 py-2 font-mono text-xs uppercase hover:bg-[#F9F9F7] hover:text-[#111111] transition-colors"
              >
                <Download className="w-3.5 h-3.5" />
                SUMMARY.MD
              </a>
              <a
                href="/api/evidence/report"
                download="report.json"
                className="inline-flex items-center gap-2 bg-[#CC0000] text-[#F9F9F7] px-3 py-2 font-mono text-xs font-bold uppercase hover:bg-[#F9F9F7] hover:text-[#111111] transition-colors"
              >
                <Download className="w-3.5 h-3.5" />
                REPORT.JSON
              </a>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse font-mono text-xs">
              <thead>
                <tr className="border-b border-[#F9F9F7]/40 text-[#E5E5E0] uppercase">
                  <th className="py-3 px-3">#</th>
                  <th className="py-3 px-3">Task ID</th>
                  <th className="py-3 px-3">Category</th>
                  <th className="py-3 px-3 text-center">nop Reward</th>
                  <th className="py-3 px-3 text-center">oracle Reward</th>
                  <th className="py-3 px-3 text-center">Regression</th>
                  <th className="py-3 px-3 text-center">Mutation</th>
                  <th className="py-3 px-3 text-right">Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F9F9F7]/20">
                {validations.map((v, idx) => (
                  <tr
                    key={v.task_id}
                    onClick={() => {
                      setSelectedTaskId(v.task_id);
                      setActiveTab("tests");
                    }}
                    className="cursor-pointer hover:bg-[#F9F9F7]/10"
                  >
                    <td className="py-3 px-3">
                      <span className="inline-block bg-[#CC0000] text-[#F9F9F7] px-1.5 py-0.5 font-bold">
                        {String(idx + 1).padStart(2, "0")}
                      </span>
                    </td>
                    <td className="py-3 px-3 font-bold">{v.task_id}</td>
                    <td className="py-3 px-3 text-[#E5E5E0]">
                      {CATEGORY_TAGS[v.category] || v.category}
                    </td>
                    <td className="py-3 px-3 text-center text-[#CC0000] font-bold">
                      {v.nop_reward.toFixed(1)}
                    </td>
                    <td className="py-3 px-3 text-center font-bold">
                      {v.oracle_reward.toFixed(1)}
                    </td>
                    <td className="py-3 px-3 text-center">
                      {v.oracle_passed_regression}/{v.oracle_total_regression}
                    </td>
                    <td className="py-3 px-3 text-center">
                      {v.mutation_result?.passed ? "CAUGHT (PASS)" : "MISSED (FAIL)"}
                    </td>
                    <td className="py-3 px-3 text-right">{v.latency_sec}s</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </main>

      {/* Editorial Inspection Drawer */}
      {selectedTask && (
        <div className="fixed inset-0 z-50 bg-[#111111]/60 flex justify-end">
          <div className="w-full max-w-4xl bg-[#F9F9F7] border-l-4 border-[#111111] h-full flex flex-col">
            {/* Drawer Header */}
            <div className="p-5 border-b-2 border-[#111111] bg-[#E5E5E0] flex items-start justify-between gap-4">
              <div>
                <div className="font-mono text-xs uppercase tracking-widest text-[#CC0000] font-bold">
                  {selectedTask.task_id} •{" "}
                  {CATEGORY_TAGS[selectedTask.category] || selectedTask.category}
                </div>
                <h3 className="font-serif text-2xl font-black mt-1">
                  {selectedTask.title}
                </h3>
              </div>
              <button
                onClick={() => setSelectedTaskId(null)}
                className="border border-[#111111] bg-[#F9F9F7] p-2 hover:bg-[#111111] hover:text-[#F9F9F7]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Drawer Tabs */}
            <div className="flex border-b border-[#111111] bg-[#F9F9F7]">
              <button
                onClick={() => setActiveTab("instruction")}
                className={`flex items-center gap-2 px-5 py-3 font-sans text-xs font-bold uppercase tracking-widest border-r border-[#111111] ${
                  activeTab === "instruction"
                    ? "bg-[#111111] text-[#F9F9F7]"
                    : "hover:bg-[#E5E5E0]"
                }`}
              >
                <FileText className="w-3.5 h-3.5" />
                instruction.md
              </button>
              <button
                onClick={() => setActiveTab("patch")}
                className={`flex items-center gap-2 px-5 py-3 font-sans text-xs font-bold uppercase tracking-widest border-r border-[#111111] ${
                  activeTab === "patch"
                    ? "bg-[#111111] text-[#F9F9F7]"
                    : "hover:bg-[#E5E5E0]"
                }`}
              >
                <FileCode2 className="w-3.5 h-3.5" />
                solution/fix.patch
              </button>
              <button
                onClick={() => setActiveTab("tests")}
                className={`flex items-center gap-2 px-5 py-3 font-sans text-xs font-bold uppercase tracking-widest border-r border-[#111111] ${
                  activeTab === "tests"
                    ? "bg-[#111111] text-[#F9F9F7]"
                    : "hover:bg-[#E5E5E0]"
                }`}
              >
                <FlaskConical className="w-3.5 h-3.5" />
                tests/ &amp; Harbor Logs
              </button>
            </div>

            {/* Drawer Content */}
            <div className="p-6 overflow-y-auto flex-1 space-y-6">
              {activeTab === "instruction" && (
                <EditorialProse markdown={selectedTask.instruction_md} />
              )}

              {activeTab === "patch" && (
                <UnifiedDiffViewer patch={selectedTask.fix_patch} />
              )}

              {activeTab === "tests" && (
                <div className="space-y-6 font-mono text-xs">
                  <div className="grid grid-cols-1 md:grid-cols-2 border-l border-t border-[#111111]">
                    <div className="border-r border-b border-[#111111] p-4">
                      <h4 className="font-sans text-xs font-bold uppercase tracking-widest text-[#CC0000] mb-2">
                        fail_to_pass.json ({selectedTask.fail_to_pass?.length || 0})
                      </h4>
                      <ul className="space-y-1">
                        {(selectedTask.fail_to_pass || []).map((id) => (
                          <li key={id} className="flex items-start gap-2">
                            <CheckSquare className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                            <span className="break-all">{id}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                    <div className="border-r border-b border-[#111111] p-4">
                      <h4 className="font-sans text-xs font-bold uppercase tracking-widest mb-2">
                        pass_to_pass.json ({selectedTask.pass_to_pass?.length || 0})
                      </h4>
                      <ul className="space-y-1 max-h-48 overflow-y-auto">
                        {(selectedTask.pass_to_pass || []).map((id) => (
                          <li key={id} className="break-all text-[#111111]/80">
                            {id}
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>

                  {validationMap[selectedTask.task_id] && (
                    <div className="space-y-4">
                      <div>
                        <h4 className="font-sans text-xs font-bold uppercase tracking-widest text-[#CC0000] mb-1">
                          NOP Verification Log (reward ={" "}
                          {validationMap[selectedTask.task_id].nop_reward})
                        </h4>
                        <pre className="border border-[#111111] bg-[#E5E5E0]/50 p-3 overflow-x-auto max-h-56 whitespace-pre-wrap">
                          {validationMap[selectedTask.task_id].nop_log}
                        </pre>
                      </div>
                      <div>
                        <h4 className="font-sans text-xs font-bold uppercase tracking-widest mb-1">
                          ORACLE Verification Log (reward ={" "}
                          {validationMap[selectedTask.task_id].oracle_reward})
                        </h4>
                        <pre className="border border-[#111111] bg-[#E5E5E0]/50 p-3 overflow-x-auto max-h-56 whitespace-pre-wrap">
                          {validationMap[selectedTask.task_id].oracle_log}
                        </pre>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
