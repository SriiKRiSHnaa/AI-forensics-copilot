import { useState, useEffect } from 'react'
import { GraphView } from './components/GraphView'
import { AgentView } from './components/AgentView'
import { DotGrid } from './components/DotGrid'
import { RiskScoreBadge } from './components/RiskScoreBadge'
import LoginPage from './components/LoginPage'
import { authFetch } from './utils/authFetch'

interface RiskSummaryData {
  risk_score: number
  severity: 'Low' | 'Medium' | 'High' | 'Critical'
  total_indicators: number
  total_enriched: number
  malicious_count: number
  contributing_factors: Array<{
    indicator: string
    entity_type: string
    reputation_score: number
    is_malicious: boolean
    threat_category: string
  }>
  cross_case_matches: Array<{
    indicator: string
    entity_type: string
    other_cases: number[]
  }>
}

interface Case {
  id: number
  name: string
  description: string
  created_at: string
}

interface Document {
  id: number
  case_id: number
  filename: string
  file_type: string
  file_size: number
  created_at: string
}

interface ExtractedEntity {
  id: number
  document_id: number
  entity_type: string
  entity_value: string
  context_snippet: string
  timestamp: string | null
  created_at: string
}

function App() {
  const [cases, setCases] = useState<Case[]>([])
  const [selectedCaseId, setSelectedCaseId] = useState<number | null>(null)
  const [activeTab, setActiveTab] = useState<'workspace' | 'graph' | 'agent'>('workspace')
  const [newCaseName, setNewCaseName] = useState('')
  const [newCaseDesc, setNewCaseDesc] = useState('')
  const [uploadFile, setUploadFile] = useState<File | null>(null)
  const [entities, setEntities] = useState<ExtractedEntity[]>([])
  const [documents, setDocuments] = useState<Document[]>([])
  const [selectedDocumentId, setSelectedDocumentId] = useState<number | null>(null)
  const [riskSummary, setRiskSummary] = useState<RiskSummaryData | null>(null)
  const [showRiskDetails, setShowRiskDetails] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(Boolean(localStorage.getItem('token')))

  const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000'
  const API_URL = `${BACKEND_URL}/api/v1`

  // Capture token from OAuth redirect (if present) and store
  useEffect(() => {
    try {
      const params = new URLSearchParams(window.location.search)
      const token = params.get('token')
      if (token) {
        localStorage.setItem('token', token)
        setIsAuthenticated(true)
        const url = new URL(window.location.href)
        url.searchParams.delete('token')
        window.history.replaceState({}, '', url.toString())
        if (window.location.pathname === '/login') {
          window.history.replaceState({}, '', '/')
        }
      } else if (localStorage.getItem('token')) {
        setIsAuthenticated(true)
        if (window.location.pathname === '/login') {
          window.history.replaceState({}, '', '/')
        }
      } else {
        setIsAuthenticated(false)
        if (window.location.pathname !== '/login') {
          window.history.replaceState({}, '', '/login')
        }
      }
    } catch (e) {
      console.warn('Auth init failed', e)
      setIsAuthenticated(false)
      if (window.location.pathname !== '/login') {
        window.history.replaceState({}, '', '/login')
      }
    }
  }, [])

  // Fetch all cases
  const fetchCases = async () => {
    try {
      const res = await authFetch(`${API_URL}/cases`)
      if (res.ok) {
        const data = await res.json()
        setCases(data)
        if (data.length > 0 && !selectedCaseId) {
          setSelectedCaseId(data[0].id)
        }
      } else {
        setError('Failed to fetch cases from backend server.')
      }
    } catch (err) {
      if ((err as Error).message === 'login_required') return
      console.error(err)
      setError('Could not connect to backend. Please ensure the FastAPI server is running on http://localhost:8000.')
    }
  }

  // Fetch case details (documents & entities)
  const fetchCaseDetails = async (caseId: number) => {
    setLoading(true)
    setError(null)
    try {
      const docsRes = await authFetch(`${API_URL}/cases/${caseId}/documents`)
      const entitiesRes = await authFetch(`${API_URL}/cases/${caseId}/entities`)
      
      if (docsRes.ok && entitiesRes.ok) {
        const docsData = await docsRes.json()
        const entitiesData = await entitiesRes.json()
        setDocuments(docsData)
        setEntities(entitiesData)
      } else {
        setError('Failed to load case data.')
      }
    } catch (err) {
      if ((err as Error).message === 'login_required') return
      console.error(err)
      setError('Error communicating with backend.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (isAuthenticated) {
      fetchCases()
    }
  }, [isAuthenticated])

  useEffect(() => {
    if (selectedCaseId) {
      setSelectedDocumentId(null)
      setShowRiskDetails(false)
      fetchCaseDetails(selectedCaseId)
      fetchRiskSummary(selectedCaseId)
    } else {
      setDocuments([])
      setEntities([])
      setSelectedDocumentId(null)
      setRiskSummary(null)
      setShowRiskDetails(false)
    }
  }, [selectedCaseId])

  // Create new case
  const handleCreateCase = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!newCaseName.trim()) return
    setError(null)
    setSuccess(null)
    try {
      const res = await authFetch(`${API_URL}/cases/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: newCaseName, description: newCaseDesc })
      })
      if (res.ok) {
        const newCase = await res.json()
        setCases([...cases, newCase])
        setSelectedCaseId(newCase.id)
        setNewCaseName('')
        setNewCaseDesc('')
        setSuccess(`Case "${newCase.name}" created successfully!`)
      } else {
        setError('Failed to create case.')
      }
    } catch (err) {
      if ((err as Error).message === 'login_required') return
      console.error(err)
      setError('Could not create case.')
    }
  }

  const handleDeleteCase = async (event: React.MouseEvent<HTMLButtonElement>, caseId: number) => {
    event.stopPropagation()
    const caseToDelete = cases.find((c) => c.id === caseId)
    if (!caseToDelete) return
    if (!window.confirm(`Delete investigation folder "${caseToDelete.name}" and all associated files?`)) return

    setLoading(true)
    setError(null)
    setSuccess(null)

    try {
      const res = await authFetch(`${API_URL}/cases/${caseId}`, {
        method: 'DELETE'
      })
      if (res.ok) {
        setSuccess(`Folder "${caseToDelete.name}" deleted successfully.`)
        setSelectedCaseId((current) => (current === caseId ? null : current))
        await fetchCases()
      } else {
        const errData = await res.json()
        setError(errData.detail || 'Failed to delete folder.')
      }
    } catch (err) {
      console.error(err)
      setError('Network error while deleting folder.')
    } finally {
      setLoading(false)
    }
  }

  const handleDeleteDocument = async (event: React.MouseEvent<HTMLButtonElement>, documentId: number) => {
    event.stopPropagation()
    if (!selectedCaseId) return
    const documentToDelete = documents.find((doc) => doc.id === documentId)
    if (!documentToDelete) return
    if (!window.confirm(`Delete ingested file "${documentToDelete.filename}"?`)) return

    setLoading(true)
    setError(null)
    setSuccess(null)

    try {
      const res = await authFetch(`${API_URL}/cases/${selectedCaseId}/documents/${documentId}`, {
        method: 'DELETE'
      })
      if (res.ok) {
        setSuccess(`File "${documentToDelete.filename}" deleted successfully.`)
        if (selectedDocumentId === documentId) {
          setSelectedDocumentId(null)
        }
        await fetchCaseDetails(selectedCaseId)
      } else {
        const errData = await res.json()
        setError(errData.detail || 'Failed to delete file.')
      }
    } catch (err) {
      console.error(err)
      setError('Network error while deleting file.')
    } finally {
      setLoading(false)
    }
  }

  // Handle file upload
  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedCaseId || !uploadFile) return
    setLoading(true)
    setError(null)
    setSuccess(null)
    
    const formData = new FormData()
    formData.append('file', uploadFile)

    try {
      const res = await authFetch(`${API_URL}/cases/${selectedCaseId}/documents`, {
        method: 'POST',
        body: formData
      })
      if (res.ok) {
        const doc = await res.json()
        setSuccess(`File "${doc.filename}" uploaded and IOCs extracted successfully!`)
        setUploadFile(null)
        // Reset file input
        const fileInput = document.getElementById('file-input') as HTMLInputElement
        if (fileInput) fileInput.value = ''
        
        fetchCaseDetails(selectedCaseId)
      } else {
        const errData = await res.json()
        setError(errData.detail || 'Failed to upload document.')
      }
    } catch (err) {
      console.error(err)
      setError('Network error during file upload.')
    } finally {
      setLoading(false)
    }
  }

  const fetchRiskSummary = async (caseId: number) => {
    try {
      const res = await authFetch(`${API_URL}/cases/${caseId}/risk-score?auto_enrich=false`)
      if (res.ok) {
        const data = await res.json()
        setRiskSummary({
          risk_score: data.risk_score,
          severity: data.severity,
          total_indicators: data.total_indicators,
          total_enriched: data.total_enriched,
          malicious_count: data.malicious_count,
          contributing_factors: data.contributing_factors || [],
          cross_case_matches: data.cross_case_matches || []
        })
      }
    } catch (err) {
      console.error(err)
    }
  }

  const handleLogout = () => {
    localStorage.removeItem('token')
    setIsAuthenticated(false)
    window.location.href = '/login'
  }

  const casesPanelHeight = Math.min(420, 140 + cases.length * 58)
  const ingestedPanelHeight = documents.length > 0 ? Math.min(420, 150 + documents.length * 70) : 150
  const visibleEntities = selectedDocumentId
    ? entities.filter((entity) => entity.document_id === selectedDocumentId)
    : entities
  const selectedDocument = documents.find((doc) => doc.id === selectedDocumentId)

  if (!isAuthenticated) {
    return <LoginPage backendUrl={BACKEND_URL} />
  }

  return (
    <div className="h-screen max-h-screen bg-slate-950 text-slate-100 flex flex-col relative overflow-hidden">
      {/* Background Dot Grid */}
      <div className="absolute inset-0 z-0 pointer-events-none opacity-45">
        <DotGrid
          dotSize={5}
          gap={15}
          baseColor="#2F293A"
          activeColor="#5227FF"
          proximity={120}
          shockRadius={250}
          shockStrength={5}
          resistance={750}
          returnDuration={1.5}
        />
      </div>

      {/* Header */}
      <header className="border-b border-slate-800/80 bg-slate-900/60 backdrop-blur-md px-6 py-4 flex items-center justify-between sticky top-0 z-10">
        <div className="flex items-center gap-3">
          <div className="h-8 w-8 rounded-lg bg-slate-950/70 border border-slate-800/80 p-1.5 shadow-lg shadow-sky-500/20 flex items-center justify-center">
            <img src="/favicon.svg" alt="AI Forensics Copilot logo" className="h-full w-full object-contain" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight bg-gradient-to-r from-sky-400 to-indigo-400 bg-clip-text text-transparent">
              AI Forensics Copilot
            </h1>
            <p className="text-xs text-slate-500">Threat Intelligence & Investigation Platform</p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex items-center bg-slate-950 p-1 rounded-lg border border-slate-800">
            <button
              onClick={() => setActiveTab('workspace')}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-all cursor-pointer ${
                activeTab === 'workspace'
                  ? 'bg-sky-500 text-slate-950 shadow'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              📁 Evidence Workspace
            </button>
            <button
              onClick={() => setActiveTab('graph')}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-all cursor-pointer ${
                activeTab === 'graph'
                  ? 'bg-sky-500 text-slate-950 shadow'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              🕸 Graph View
            </button>
            <button
              onClick={() => setActiveTab('agent')}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-all cursor-pointer ${
                activeTab === 'agent'
                  ? 'bg-sky-500 text-slate-950 shadow'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              🤖 Agent
            </button>
          </div>

          <div className="flex items-center gap-3 border-l border-slate-800 pl-3">
            <button
              onClick={handleLogout}
              className="px-3 py-1.5 rounded-md text-xs font-semibold bg-rose-500 text-slate-950 shadow"
            >
              Log Out
            </button>
          </div>
        </div>
      </header>

      {/* Main Layout */}
      <main className="flex-1 w-full relative z-10 flex flex-col overflow-auto px-6 py-6">
        {activeTab === 'graph' ? (
          <GraphView
            selectedCaseId={selectedCaseId}
            caseName={cases.find(c => c.id === selectedCaseId)?.name}
            apiUrl={API_URL}
          />
        ) : activeTab === 'agent' ? (
          <AgentView
            selectedCaseId={selectedCaseId}
            caseName={cases.find(c => c.id === selectedCaseId)?.name}
            apiUrl={API_URL}
          />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-4 gap-6 flex-1 min-h-0 overflow-visible max-w-7xl w-full mx-auto">
            
            {/* Left Column: Case Control */}
            <section className="lg:col-span-1 flex flex-col gap-6 h-full overflow-visible">
              {/* Create Case */}
              <div className="bg-slate-900/55 backdrop-blur-xl border border-white/10 rounded-xl p-5 shadow-[0_12px_40px_rgba(2,6,23,0.35)]">
                <h2 className="text-sm font-semibold uppercase tracking-wider text-sky-400 mb-4">Create Case</h2>
                <form onSubmit={handleCreateCase} className="flex flex-col gap-3">
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">Case Name</label>
                    <input
                      type="text"
                      required
                      placeholder="e.g. Operation Shadow"
                      value={newCaseName}
                      onChange={(e) => setNewCaseName(e.target.value)}
                      className="w-full bg-slate-950/50 backdrop-blur-sm border border-slate-800/80 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-sky-500 transition-colors"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">Description</label>
                    <textarea
                      placeholder="Case brief details..."
                      rows={2}
                      value={newCaseDesc}
                      onChange={(e) => setNewCaseDesc(e.target.value)}
                      className="w-full bg-slate-950/50 backdrop-blur-sm border border-slate-800/80 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-sky-500 transition-colors resize-none"
                    />
                  </div>
                  <button
                    type="submit"
                    className="w-full bg-sky-500 hover:bg-sky-400 text-slate-950 text-sm font-semibold py-2 rounded-lg transition-colors cursor-pointer"
                  >
                    + New Case
                  </button>
                </form>
              </div>

              {/* Cases Selector */}
              <div
                className="bg-slate-900/55 backdrop-blur-xl border border-white/10 rounded-xl p-5 shadow-[0_12px_40px_rgba(2,6,23,0.35)] flex flex-col overflow-hidden"
                style={{ maxHeight: `${casesPanelHeight}px` }}
              >
                <h2 className="text-sm font-semibold uppercase tracking-wider text-sky-400 mb-4 shrink-0">Investigation Folders</h2>
                {cases.length === 0 ? (
                  <p className="text-xs text-slate-500 italic">No cases found. Create one above.</p>
                ) : (
                  <div className="flex flex-col gap-2 overflow-y-auto pr-1">
                    {cases.map((c: Case) => (
                      <div
                        key={c.id}
                        className={`w-full flex items-center justify-between gap-3 px-3 py-2.5 rounded-lg text-sm transition-all border ${
                          selectedCaseId === c.id
                            ? 'bg-sky-500/10 border-sky-500/30 text-sky-300'
                            : 'bg-slate-950/40 border-transparent text-slate-400 hover:bg-slate-800/40 hover:text-slate-200'
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => setSelectedCaseId(c.id)}
                          className="text-left flex-1 min-w-0"
                        >
                          <div className="font-medium truncate">{c.name}</div>
                          {c.description && <div className="text-xs text-slate-500 mt-0.5 truncate">{c.description}</div>}
                        </button>
                        <button
                          type="button"
                          onClick={(event) => handleDeleteCase(event, c.id)}
                          disabled={loading}
                          className={`flex h-8 w-8 items-center justify-center rounded-full border ${loading ? 'border-slate-700 bg-slate-800 text-slate-500 cursor-not-allowed' : 'border-slate-700 bg-slate-950 text-slate-400 hover:border-red-500 hover:bg-red-500/10 hover:text-red-400'} transition`}
                          aria-label={`Delete folder ${c.name}`}
                        >
                          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4">
                            <line x1="18" y1="6" x2="6" y2="18" />
                            <line x1="6" y1="6" x2="18" y2="18" />
                          </svg>
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Ingested Files */}
              <div
                className="bg-slate-900/55 backdrop-blur-xl border border-white/10 rounded-xl p-5 shadow-[0_12px_40px_rgba(2,6,23,0.35)] flex flex-col overflow-hidden"
                style={{ maxHeight: `${ingestedPanelHeight}px` }}
              >
                <h3 className="text-xs font-semibold uppercase tracking-wider text-indigo-400 mb-4 shrink-0">Ingested Files</h3>
                {documents.length === 0 ? (
                  <div className="text-xs text-slate-500 italic py-6 text-center">No files ingested yet.</div>
                ) : (
                  <div className="flex flex-col gap-2 overflow-y-auto pr-1">
                    {documents.map((doc: Document) => {
                      const isActive = selectedDocumentId === doc.id
                      return (
                        <div
                          key={doc.id}
                          className={`w-full flex items-center justify-between rounded-lg border p-3 text-xs transition-all ${
                            isActive
                              ? 'bg-sky-500/10 border-sky-500/30 text-slate-200'
                              : 'bg-slate-950/60 border-slate-800/80 text-slate-300 hover:bg-slate-800/40'
                          }`}
                        >
                          <button
                            type="button"
                            onClick={() => setSelectedDocumentId((current) => (current === doc.id ? null : doc.id))}
                            className="text-left flex-1 min-w-0"
                          >
                            <div className="flex justify-between items-center gap-2">
                              <div className="truncate pr-2 min-w-0">
                                <div className="font-semibold truncate" title={doc.filename}>{doc.filename}</div>
                                <div className="text-slate-500 mt-0.5 font-mono">{(doc.file_size / 1024).toFixed(1)} KB | {doc.file_type}</div>
                              </div>
                              <span className="text-[10px] bg-sky-950 text-sky-400 px-2 py-0.5 rounded border border-sky-800/30 shrink-0">Parsed</span>
                            </div>
                          </button>
                          <button
                            type="button"
                            onClick={(event) => handleDeleteDocument(event, doc.id)}
                            disabled={loading}
                            className={`ml-3 flex h-8 w-8 items-center justify-center rounded-full border transition ${loading ? 'border-slate-700 bg-slate-800 text-slate-500 cursor-not-allowed' : 'border-slate-700 bg-slate-950 text-slate-400 hover:border-red-500 hover:bg-red-500/10 hover:text-red-400'}`}
                            aria-label={`Delete file ${doc.filename}`}
                          >
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4">
                              <line x1="18" y1="6" x2="6" y2="18" />
                              <line x1="6" y1="6" x2="18" y2="18" />
                            </svg>
                          </button>
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>
            </section>

            {/* Right Column: Case Workspace */}
            <section className="lg:col-span-3 flex flex-col gap-6 h-full overflow-visible">
              
              {/* Notifications */}
              {error && (
                <div className="bg-red-950/30 border border-red-500/20 text-red-300 px-4 py-3 rounded-lg text-sm shrink-0">
                  ⚠ {error}
                </div>
              )}
              {success && (
                <div className="bg-emerald-950/30 border border-emerald-500/20 text-emerald-300 px-4 py-3 rounded-lg text-sm shrink-0">
                  ✓ {success}
                </div>
              )}

              {selectedCaseId ? (
                <>
                  {/* Evidence Upload Header */}
                  <div className="bg-slate-900/55 backdrop-blur-xl border border-white/10 rounded-xl p-5 shadow-[0_12px_40px_rgba(2,6,23,0.35)] grid grid-cols-1 md:grid-cols-2 gap-6 items-start shrink-0 overflow-auto">
                    <div className="min-h-[96px]">
                      <h2 className="text-lg font-semibold text-slate-200">
                        Case Workspace: {cases.find((c: Case) => c.id === selectedCaseId)?.name}
                      </h2>
                      <p className="text-xs text-slate-400 mt-1 mb-3">
                        Upload forensic evidence logs, raw emails, or CSV reports to scan for cyber indicators.
                      </p>
                      <RiskScoreBadge
                        caseId={selectedCaseId}
                        apiUrl={API_URL}
                        isExpanded={showRiskDetails}
                        onToggle={() => setShowRiskDetails((value) => !value)}
                      />
                    </div>
                    
                    <form onSubmit={handleUpload} className="flex gap-2 justify-end">
                      <input
                        id="file-input"
                        type="file"
                        required
                        onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                        className="file:bg-slate-800/80 file:border-none file:text-slate-200 file:text-xs file:px-3 file:py-2 file:rounded-lg file:mr-2 text-xs text-slate-400 border border-slate-800/80 bg-slate-950/50 rounded-lg p-1.5 focus:outline-none flex-1 max-w-[250px]"
                      />
                      <button
                        type="submit"
                        disabled={loading || !uploadFile}
                        className="bg-sky-500 hover:bg-sky-400 text-slate-950 text-xs font-bold px-4 py-2 rounded-lg transition-colors disabled:opacity-50 cursor-pointer"
                      >
                        {loading ? 'Processing...' : 'Upload & Extract'}
                      </button>
                    </form>
                  </div>

                  {/* Risk Overview and Extracted Indicators */}
                  <div className="bg-slate-900/55 backdrop-blur-xl border border-white/10 rounded-xl p-5 shadow-[0_12px_40px_rgba(2,6,23,0.35)] flex flex-col overflow-hidden min-h-[320px] gap-4">
                    {showRiskDetails && riskSummary && (
                      <div className="rounded-lg border border-slate-800/80 bg-slate-950/60 p-3">
                        <div className="flex items-center justify-between mb-2">
                          <h3 className="text-xs font-semibold uppercase tracking-wider text-indigo-400">Risk Overview</h3>
                          <span className="text-[11px] font-semibold text-slate-300">{riskSummary.risk_score.toFixed(0)}/100</span>
                        </div>
                        <div className="grid grid-cols-3 gap-3 text-center text-xs">
                          <div>
                            <div className="text-base font-semibold text-slate-200">{riskSummary.risk_score.toFixed(0)}</div>
                            <div className="text-[10px] text-slate-500 uppercase">Score</div>
                          </div>
                          <div>
                            <div className="text-base font-semibold text-slate-200">{riskSummary.malicious_count}</div>
                            <div className="text-[10px] text-slate-500 uppercase">Malicious IOCs</div>
                          </div>
                          <div>
                            <div className="text-base font-semibold text-slate-200">{riskSummary.total_enriched}/{riskSummary.total_indicators}</div>
                            <div className="text-[10px] text-slate-500 uppercase">Enriched</div>
                          </div>
                        </div>
                      </div>
                    )}

                    <div className="flex-1 flex flex-col overflow-hidden">
                      <div className="flex justify-between items-center mb-4 shrink-0">
                        <div>
                          <h3 className="text-xs font-semibold uppercase tracking-wider text-indigo-400">Extracted IOCs & Entities</h3>
                          {selectedDocument ? (
                            <p className="text-[10px] text-slate-500 mt-1">Showing results for {selectedDocument.filename}</p>
                          ) : (
                            <p className="text-[10px] text-slate-500 mt-1">Showing results for all ingested files</p>
                          )}
                        </div>
                        <span className="text-[10px] font-mono bg-indigo-950/50 text-indigo-300 px-2 py-0.5 rounded border border-indigo-800/20">
                          Total: {visibleEntities.length}
                        </span>
                      </div>

                      {visibleEntities.length === 0 ? (
                        <div className="text-xs text-slate-500 italic flex-1 flex items-center justify-center py-12">
                          No indicators extracted yet for this file. Upload files to process IOC extraction.
                        </div>
                      ) : (
                        <div className="flex-1 overflow-y-auto overflow-x-auto min-h-0">
                          <table className="w-full text-left text-xs border-collapse">
                            <thead className="sticky top-0 bg-slate-900/95 backdrop-blur-sm z-10">
                              <tr className="border-b border-slate-800 text-slate-400">
                                <th className="py-2 px-3">Type</th>
                                <th className="py-2 px-3">Value</th>
                                <th className="py-2 px-3">Log Timestamp</th>
                                <th className="py-2 px-3">Snippet</th>
                                <th className="py-2 px-3">Risk Score</th>
                                <th className="py-2 px-3">Cross-Case Signals</th>
                              </tr>
                            </thead>
                            <tbody>
                              {visibleEntities.map((ent: ExtractedEntity) => (
                                <tr key={ent.id} className="border-b border-slate-800/50 hover:bg-slate-800/20 transition-colors">
                                  <td className="py-2.5 px-3">
                                    <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                      ent.entity_type === 'IP' ? 'bg-amber-950 text-amber-400 border border-amber-800/30' :
                                      ent.entity_type === 'Domain' ? 'bg-teal-950 text-teal-400 border border-teal-800/30' :
                                      ent.entity_type === 'Hash' ? 'bg-red-950 text-red-400 border border-red-800/30' :
                                      ent.entity_type === 'URL' ? 'bg-purple-950 text-purple-400 border border-purple-800/30' :
                                      ent.entity_type === 'Email' ? 'bg-pink-950 text-pink-400 border border-pink-800/30' :
                                      'bg-blue-950 text-blue-400 border border-blue-800/30'
                                    }`}>
                                      {ent.entity_type}
                                    </span>
                                  </td>
                                  <td className="py-2.5 px-3 font-mono font-medium text-slate-300 break-all select-all">{ent.entity_value}</td>
                                  <td className="py-2.5 px-3 text-slate-400 font-mono">
                                    {ent.timestamp ? new Date(ent.timestamp).toISOString().replace('T', ' ').substring(0, 19) : 'N/A'}
                                  </td>
                                  <td className="py-2.5 px-3 text-slate-500 truncate max-w-[200px]" title={ent.context_snippet}>
                                    {ent.context_snippet}
                                  </td>
                                  <td className="py-2.5 px-3 text-slate-400">
                                    {(() => {
                                      const contributor = riskSummary?.contributing_factors?.find((factor) => factor.indicator === ent.entity_value)
                                      return contributor ? (
                                        <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-950 text-amber-400 border border-amber-800/30">
                                          {contributor.reputation_score.toFixed(0)}
                                        </span>
                                      ) : (
                                        <span className="text-slate-500">—</span>
                                      )
                                    })()}
                                  </td>
                                  <td className="py-2.5 px-3 text-slate-400">
                                    {(() => {
                                      const crossCase = riskSummary?.cross_case_matches?.find((match) => match.indicator === ent.entity_value)
                                      return crossCase ? (
                                        <span className="block text-[10px] px-2 py-0.5 rounded bg-slate-800 text-slate-200 border border-slate-700">
                                          cases {crossCase.other_cases.join(', ')}
                                        </span>
                                      ) : (
                                        <span className="text-slate-500">—</span>
                                      )
                                    })()}
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>
                  </div>
                </>
              ) : (
                <div className="flex-1 bg-slate-900/50 backdrop-blur-md border border-slate-800/80 rounded-xl p-12 text-center flex flex-col items-center justify-center">
                  <div className="h-12 w-12 rounded-xl bg-slate-950 border border-slate-800 flex items-center justify-center text-slate-400 text-xl mb-4">
                    📁
                  </div>
                  <h3 className="text-base font-semibold text-slate-300">Select or Create a Case</h3>
                  <p className="text-xs text-slate-500 max-w-md mt-2">
                    Get started by selecting an existing investigation folder from the list or creating a new case using the sidebar controls.
                  </p>
                </div>
              )}
            </section>
          </div>
        )}
      </main>
    </div>
  )
}

export default App
