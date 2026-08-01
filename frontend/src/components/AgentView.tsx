import React, { useState, useEffect, useRef } from 'react'
import { jsPDF } from 'jspdf'
import { authFetch } from '../utils/authFetch'

interface AgentStep {
  id: number
  step_number: number
  reasoning: string
  tool_called: string
  tool_input: Record<string, any> | string
  tool_output: Record<string, any> | string
  timestamp: string | null
}

interface AgentRun {
  id: number
  case_id: number
  goal: string
  status: 'running' | 'completed' | 'failed'
  created_at: string | null
  updated_at: string | null
  steps: AgentStep[]
  final_report: string | null
}

interface AgentViewProps {
  selectedCaseId: number | null
  caseName?: string
  apiUrl: string
}

const TOOL_LABELS: Record<string, { label: string; icon: string; color: string }> = {
  search_case_entities: { label: 'Querying case entities', icon: '🗂️', color: 'text-sky-400 border-sky-800/30 bg-sky-950/40' },
  enrich_ioc: { label: 'Enriching IOC (threat intel)', icon: '🛰️', color: 'text-amber-400 border-amber-800/30 bg-amber-950/40' },
  search_case_documents: { label: 'Searching document evidence', icon: '📄', color: 'text-teal-400 border-teal-800/30 bg-teal-950/40' },
  correlate_across_cases: { label: 'Correlating across cases', icon: '🕸️', color: 'text-indigo-400 border-indigo-800/30 bg-indigo-950/40' },
  FINISH: { label: 'Finalizing findings', icon: '✅', color: 'text-emerald-400 border-emerald-800/30 bg-emerald-950/40' },
}

// Lightweight markdown-ish renderer so we don't need to pull in a new dependency
function renderReport(markdown: string) {
  const lines = markdown.split('\n')
  const elements: React.ReactNode[] = []
  let listBuffer: string[] = []

  const flushList = (key: string) => {
    if (listBuffer.length > 0) {
      elements.push(
        <ul key={key} className="list-disc pl-5 space-y-1 my-2">
          {listBuffer.map((item, i) => (
            <li key={i} className="text-slate-300 text-sm" dangerouslySetInnerHTML={{ __html: inlineFormat(item) }} />
          ))}
        </ul>
      )
      listBuffer = []
    }
  }

  const inlineFormat = (text: string) =>
    text
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/\*\*(.+?)\*\*/g, '<strong class="text-slate-100">$1</strong>')
      .replace(/`(.+?)`/g, '<code class="bg-slate-800 text-sky-400 px-1 py-0.5 rounded text-xs font-mono">$1</code>')
      .replace(/\*(.+?)\*/g, '<em>$1</em>')

  lines.forEach((raw, idx) => {
    const line = raw.trimEnd()
    if (line.startsWith('# ')) {
      flushList(`list-${idx}`)
      elements.push(<h1 key={idx} className="text-lg font-bold text-sky-400 mt-4 mb-2">{line.slice(2)}</h1>)
    } else if (line.startsWith('## ')) {
      flushList(`list-${idx}`)
      elements.push(<h2 key={idx} className="text-base font-semibold text-indigo-400 mt-4 mb-2">{line.slice(3)}</h2>)
    } else if (line.startsWith('### ')) {
      flushList(`list-${idx}`)
      elements.push(<h3 key={idx} className="text-sm font-semibold text-slate-200 mt-3 mb-1">{line.slice(4)}</h3>)
    } else if (line.startsWith('- ')) {
      listBuffer.push(line.slice(2))
    } else if (line.startsWith('> ')) {
      flushList(`list-${idx}`)
      elements.push(
        <blockquote key={idx} className="border-l-2 border-sky-700 pl-3 my-2 text-slate-400 text-sm italic"
          dangerouslySetInnerHTML={{ __html: inlineFormat(line.slice(2)) }} />
      )
    } else if (line === '---') {
      flushList(`list-${idx}`)
      elements.push(<hr key={idx} className="border-slate-800 my-4" />)
    } else if (line.trim() === '') {
      flushList(`list-${idx}`)
    } else {
      flushList(`list-${idx}`)
      elements.push(<p key={idx} className="text-sm text-slate-300 leading-relaxed my-1" dangerouslySetInnerHTML={{ __html: inlineFormat(line) }} />)
    }
  })
  flushList('list-end')
  return elements
}

function buildReportPdf(markdown: string, title: string) {
  const safeTitle = title || 'Investigation Findings Report'
  const normalized = markdown.replace(/\r\n/g, '\n').trim()
  const lines = normalized ? normalized.split('\n') : ['No report content available.']

  const doc = new jsPDF({ unit: 'pt', format: 'a4' })
  const pageWidth = doc.internal.pageSize.getWidth()
  const pageHeight = doc.internal.pageSize.getHeight()
  const margin = 40
  const lineHeight = 14
  let y = 48

  const addSectionDivider = () => {
    doc.setDrawColor(184, 199, 216)
    doc.line(margin, y, pageWidth - margin, y)
    y += 10
  }

  const writeWrappedText = (text: string, indent = 0, isBullet = false) => {
    const safeText = text.replace(/\s+/g, ' ').trim()
    if (!safeText) return

    const width = pageWidth - margin * 2 - indent
    const words = safeText.split(' ')
    let currentLine = ''

    const flushLine = (lineToFlush: string) => {
      if (!lineToFlush) return
      if (y > pageHeight - 40) {
        doc.addPage()
        y = 48
      }
      const x = margin + indent + (isBullet ? 8 : 0)
      doc.text(lineToFlush, x, y)
      y += lineHeight
    }

    const pushLongWord = (word: string) => {
      let remaining = word
      while (remaining.length > 0) {
        const chunkSize = Math.max(10, Math.floor(width / 4.5))
        const chunk = remaining.slice(0, chunkSize)
        remaining = remaining.slice(chunkSize)
        flushLine(chunk)
      }
    }

    words.forEach((word) => {
      if (!word) return
      const candidate = currentLine ? `${currentLine} ${word}` : word
      if (doc.getTextWidth(candidate) <= width) {
        currentLine = candidate
        return
      }

      if (currentLine) {
        flushLine(currentLine)
        currentLine = ''
      }

      if (doc.getTextWidth(word) <= width) {
        currentLine = word
      } else {
        pushLongWord(word)
      }
    })

    if (currentLine) {
      flushLine(currentLine)
    }
  }

  const formatPlainTextLine = (line: string) => {
    let cleaned = line.replace(/\t/g, '    ').trimEnd()
    cleaned = cleaned.replace(/^###\s+/, '')
    cleaned = cleaned.replace(/^##\s+/, '')
    cleaned = cleaned.replace(/^#\s+/, '')
    cleaned = cleaned.replace(/^>\s*/, '')
    cleaned = cleaned.replace(/^-\s+/, '• ')
    cleaned = cleaned.replace(/\*\*(.*?)\*\*/g, '$1')
    cleaned = cleaned.replace(/`([^`]+)`/g, '$1')
    cleaned = cleaned.replace(/\*(.*?)\*/g, '$1')
    return cleaned
  }

  doc.setFillColor(247, 250, 252)
  doc.rect(0, 0, pageWidth, 120, 'F')
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(18)
  doc.text(safeTitle, margin, 70)
  doc.setFont('helvetica', 'normal')
  doc.setFontSize(10)
  doc.setTextColor(84, 100, 118)
  doc.text('Generated by AI-forensics-copilot', margin, 92)
  doc.text(`Prepared: ${new Date().toLocaleString()}`, margin, 108)
  doc.setTextColor(0, 0, 0)
  y = 140

  doc.setFontSize(10)
  lines.forEach((line) => {
    const trimmed = formatPlainTextLine(line)
    if (!trimmed) {
      y += lineHeight
      return
    }

    if (line.startsWith('## ') || line.startsWith('### ') || line.startsWith('# ')) {
      if (y > pageHeight - 80) {
        doc.addPage()
        y = 48
      }
      addSectionDivider()
      doc.setFont('helvetica', 'bold')
      doc.setFontSize(12)
      writeWrappedText(trimmed, 0)
      y += 2
      doc.setFont('helvetica', 'normal')
      doc.setFontSize(10)
      return
    }

    if (trimmed.startsWith('• ')) {
      writeWrappedText(trimmed, 10, true)
      return
    }

    writeWrappedText(trimmed)
  })

  return doc.output('blob')
}

export const AgentView: React.FC<AgentViewProps> = ({ selectedCaseId, caseName, apiUrl }) => {
  const [goal, setGoal] = useState('Investigate this case and produce findings')
  const [run, setRun] = useState<AgentRun | null>(null)
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const trailEndRef = useRef<HTMLDivElement | null>(null)

  const stopPolling = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current)
      pollRef.current = null
    }
  }

  const pollRun = async (runId: number) => {
    try {
      const res = await authFetch(`${apiUrl}/agent-runs/${runId}`)
      if (res.ok) {
        const data: AgentRun = await res.json()
        setRun(data)
        if (data.status === 'completed' || data.status === 'failed') {
          stopPolling()
        }
      } else {
        setError('Failed to fetch investigation status.')
        stopPolling()
      }
    } catch (err) {
      console.error(err)
      setError('Lost connection to backend while polling investigation.')
      stopPolling()
    }
  }

  const handleStartInvestigation = async () => {
    if (!selectedCaseId) return
    setStarting(true)
    setError(null)
    setRun(null)
    stopPolling()
    try {
      const res = await authFetch(`${apiUrl}/cases/${selectedCaseId}/investigate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ goal }),
      })
      if (res.ok) {
        const data = await res.json()
        // Seed initial run state, then start polling for step trail
        setRun({
          id: data.run_id,
          case_id: selectedCaseId,
          goal,
          status: 'running',
          created_at: null,
          updated_at: null,
          steps: [],
          final_report: null,
        })
        pollRef.current = setInterval(() => pollRun(data.run_id), 2000)
      } else {
        const errJson = await res.json().catch(() => ({}))
        setError(errJson.detail || 'Failed to start investigation.')
      }
    } catch (err) {
      console.error(err)
      setError('Could not connect to backend to start investigation.')
    } finally {
      setStarting(false)
    }
  }

  useEffect(() => {
    // Reset agent state when switching cases, stop any active polling
    setRun(null)
    setError(null)
    stopPolling()
    return () => stopPolling()
  }, [selectedCaseId])

  useEffect(() => {
    trailEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [run?.steps.length])

  useEffect(() => () => stopPolling(), [])

  const handleDownloadReport = () => {
    if (!run?.final_report) return
    const pdfBlob = buildReportPdf(run.final_report, caseName || 'Investigation Findings Report')
    const url = URL.createObjectURL(pdfBlob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${(caseName || 'investigation').toLowerCase().replace(/\s+/g, '-')}-findings-report.pdf`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
  }

  if (!selectedCaseId) {
    return (
      <div className="flex-1 bg-slate-900 border border-slate-800 rounded-xl p-12 text-center flex flex-col items-center justify-center">
        <div className="h-12 w-12 rounded-xl bg-slate-950 border border-slate-800 flex items-center justify-center text-slate-400 text-xl mb-4">
          🤖
        </div>
        <h3 className="text-base font-semibold text-slate-300">Select a Case First</h3>
        <p className="text-xs text-slate-500 max-w-md mt-2">
          Choose an investigation folder from the Evidence Workspace tab, then return here to launch the agent.
        </p>
      </div>
    )
  }

  return (
    <div className="flex flex-col h-[calc(100vh-140px)] bg-slate-950 rounded-xl border border-slate-800 overflow-hidden relative">
      {/* Top toolbar */}
      <div className="bg-slate-900/60 backdrop-blur-xl border-b border-white/10 p-4 flex flex-wrap items-center justify-between gap-4 z-10 shadow-[0_8px_30px_rgba(2,6,23,0.25)]">
        <div className="flex items-center gap-3">
          <h2 className="text-sm font-semibold tracking-wide text-sky-400 uppercase">
            Investigation Agent
          </h2>
          {caseName && (
            <span className="text-xs font-mono bg-slate-800 text-slate-300 px-2 py-0.5 rounded">
              Folder: {caseName}
            </span>
          )}
          {run && (
            <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${
              run.status === 'running' ? 'text-amber-400 border-amber-800/30 bg-amber-950/40 animate-pulse' :
              run.status === 'completed' ? 'text-emerald-400 border-emerald-800/30 bg-emerald-950/40' :
              'text-red-400 border-red-800/30 bg-red-950/40'
            }`}>
              {run.status.toUpperCase()}
            </span>
          )}
        </div>
      </div>

      {/* Goal input + start button */}
      <div className="bg-slate-900/60 backdrop-blur-xl border-b border-white/10 p-4 flex flex-col sm:flex-row gap-3 shadow-[0_8px_30px_rgba(2,6,23,0.2)]">
        <input
          type="text"
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
          disabled={run?.status === 'running'}
          placeholder="Investigation goal..."
          className="flex-1 bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-sky-500 transition-colors disabled:opacity-50"
        />
        <button
          onClick={handleStartInvestigation}
          disabled={starting || run?.status === 'running'}
          className="bg-sky-500 hover:bg-sky-400 text-slate-950 text-xs font-bold px-5 py-2 rounded-lg transition-colors disabled:opacity-50 cursor-pointer whitespace-nowrap"
        >
          {run?.status === 'running' ? 'Investigating...' : starting ? 'Starting...' : '▶ Start Investigation'}
        </button>
      </div>

      {error && (
        <div className="mx-4 mt-3 bg-red-950/30 border border-red-500/20 text-red-300 px-4 py-3 rounded-lg text-sm">
          ⚠ {error}
        </div>
      )}

      {/* Main content: step trail + report */}
      <div className="flex-1 min-h-0 overflow-hidden p-4 grid grid-cols-1 xl:grid-cols-2 gap-4">
        {/* Reasoning trail */}
        <div className="bg-slate-900/60 backdrop-blur-xl border border-white/10 rounded-xl p-4 flex flex-col min-h-0 shadow-[0_12px_40px_rgba(2,6,23,0.3)]">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-indigo-400 mb-3 shrink-0">
            Agent Reasoning Trail
          </h3>
          {!run || run.steps.length === 0 ? (
            <div className="flex-1 flex items-center justify-center text-xs text-slate-500 italic text-center py-8">
              {run?.status === 'running'
                ? 'Agent is thinking — first step incoming...'
                : 'No active investigation. Start one above to see the agent plan and act step by step.'}
            </div>
          ) : (
            <div className="flex-1 min-h-0 overflow-y-auto pr-2">
              <div className="flex flex-col gap-3">
                {run.steps.map((step) => {
                  const meta = TOOL_LABELS[step.tool_called] || { label: step.tool_called, icon: '🔧', color: 'text-slate-400 border-slate-700 bg-slate-800/40' }
                  return (
                    <div key={step.id} className="bg-slate-950/60 border border-slate-800/80 rounded-lg p-3">
                      <div className="flex items-center justify-between mb-1.5">
                        <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${meta.color}`}>
                          {meta.icon} Step {step.step_number} · {meta.label}
                        </span>
                        {step.timestamp && (
                          <span className="text-[10px] text-slate-600 font-mono">
                            {new Date(step.timestamp).toISOString().substring(11, 19)}
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-slate-400 mb-2 leading-relaxed">{step.reasoning}</p>
                      <details className="text-[11px]">
                        <summary className="cursor-pointer text-slate-500 hover:text-slate-300 select-none">
                          View tool input / output
                        </summary>
                        <div className="mt-2 grid grid-cols-1 gap-2">
                          <div>
                            <div className="text-slate-600 mb-0.5">Input</div>
                            <pre className="bg-black/30 rounded p-2 overflow-x-auto text-slate-400 font-mono text-[10px] whitespace-pre-wrap break-all">
                              {typeof step.tool_input === 'string' ? step.tool_input : JSON.stringify(step.tool_input, null, 2)}
                            </pre>
                          </div>
                          <div>
                            <div className="text-slate-600 mb-0.5">Output</div>
                            <pre className="bg-black/30 rounded p-2 overflow-x-auto text-slate-400 font-mono text-[10px] whitespace-pre-wrap break-all max-h-40">
                              {typeof step.tool_output === 'string' ? step.tool_output : JSON.stringify(step.tool_output, null, 2)}
                            </pre>
                          </div>
                        </div>
                      </details>
                    </div>
                  )
                })}
                {run.status === 'running' && (
                  <div className="flex items-center gap-2 text-xs text-amber-400 px-1">
                    <span className="h-1.5 w-1.5 rounded-full bg-amber-400 animate-pulse"></span>
                    Agent is deciding its next action...
                  </div>
                )}
                <div ref={trailEndRef} />
              </div>
            </div>
          )}
        </div>

        {/* Final report */}
        <div className="bg-slate-900/60 backdrop-blur-xl border border-white/10 rounded-xl p-4 flex flex-col min-h-0 shadow-[0_12px_40px_rgba(2,6,23,0.3)]">
          <div className="flex items-center justify-between gap-2 mb-3 shrink-0">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-indigo-400">
              Findings Report
            </h3>
            {run?.status === 'completed' && run.final_report && (
              <button
                type="button"
                onClick={handleDownloadReport}
                className="text-[11px] font-semibold text-slate-200 bg-slate-800 hover:bg-slate-700 border border-slate-700 rounded-lg px-3 py-1.5 transition-colors"
              >
                ⬇ Download PDF
              </button>
            )}
          </div>
          {!run || run.status !== 'completed' || !run.final_report ? (
            <div className="flex-1 flex items-center justify-center text-xs text-slate-500 italic text-center py-8">
              {run?.status === 'failed'
                ? 'Investigation failed. Check the reasoning trail for error details.'
                : run?.status === 'running'
                ? 'Report will appear here once the agent completes its investigation.'
                : 'No report generated yet.'}
            </div>
          ) : (
            <div className="flex-1 min-h-0 overflow-y-auto pr-1">
              {renderReport(run.final_report)}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
