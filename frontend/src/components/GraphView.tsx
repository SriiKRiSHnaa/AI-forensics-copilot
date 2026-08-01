import React, { useState, useEffect, useRef } from 'react'
import ForceGraph2D, { type ForceGraphMethods } from 'react-force-graph-2d'
import { authFetch } from '../utils/authFetch'

interface GraphNode {
  id: string
  label: string
  type: string
  value: string
  properties?: Record<string, any>
  case_ids?: number[]
  first_seen?: string
  is_target?: boolean
  is_cross_case?: boolean
  x?: number
  y?: number
}

interface GraphEdge {
  id: string
  source: string | GraphNode
  target: string | GraphNode
  type: string
  weight?: number
  properties?: Record<string, any>
}

interface GraphData {
  nodes: GraphNode[]
  edges: GraphEdge[]
  cases_involved?: number[]
}

interface GraphViewProps {
  selectedCaseId: number | null
  caseName?: string
  apiUrl: string
}

// Color coding mapping
const TYPE_COLORS: Record<string, string> = {
  IP: '#f59e0b',        // Amber
  Domain: '#14b8a6',    // Teal
  Hash: '#ef4444',      // Red
  Email: '#ec4899',     // Pink
  URL: '#a855f7',       // Purple
  Person: '#3b82f6',    // Blue
  Organization: '#10b981', // Emerald
  Case: '#06b6d4',      // Cyan
  Entity: '#64748b'     // Slate
}

export const GraphView: React.FC<GraphViewProps> = ({ selectedCaseId, caseName, apiUrl }) => {
  const [graphData, setGraphData] = useState<GraphData>({ nodes: [], edges: [] })
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [syncing, setSyncing] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const fgRef = useRef<ForceGraphMethods | undefined>(undefined)

  // Fetch subgraph for currently selected case
  const fetchCaseGraph = async (caseId: number) => {
    setLoading(true)
    setError(null)
    try {
      const res = await authFetch(`${apiUrl}/graph/case/${caseId}`)
      if (res.ok) {
        const data = await res.json()
        setGraphData({
          nodes: data.nodes || [],
          edges: data.edges || []
        })
        setSelectedNode(null)
      } else {
        const errJson = await res.json()
        setError(errJson.detail || 'Failed to load case graph.')
      }
    } catch (err) {
      console.error(err)
      setError('Could not connect to Neo4j graph API.')
    } finally {
      setLoading(false)
    }
  }

  // Trigger cross-case correlation for a specific entity value
  const handleCorrelate = async (entityValue: string) => {
    if (!entityValue) return
    setLoading(true)
    setError(null)
    setMessage(null)
    try {
      const res = await authFetch(`${apiUrl}/graph/entity/${encodeURIComponent(entityValue)}/correlate`)
      if (res.ok) {
        const data = await res.json()
        setGraphData({
          nodes: data.nodes || [],
          edges: data.edges || [],
          cases_involved: data.cases_involved || []
        })
        const target = (data.nodes || []).find((n: GraphNode) => n.value === entityValue || n.is_target)
        if (target) {
          setSelectedNode(target)
        }
        setMessage(`Cross-case correlation computed for "${entityValue}". Found ${data.cases_involved?.length || 0} associated case(s).`)
      } else {
        setError('Correlation query failed.')
      }
    } catch (err) {
      console.error(err)
      setError('Error performing correlation.')
    } finally {
      setLoading(false)
    }
  }

  // Sync graph manually
  const handleSyncGraph = async () => {
    if (!selectedCaseId) return
    setSyncing(true)
    setError(null)
    setMessage(null)
    try {
      const res = await authFetch(`${apiUrl}/cases/${selectedCaseId}/sync-graph`, {
        method: 'POST'
      })
      if (res.ok) {
        const data = await res.json()
        setMessage(`Successfully synced case to graph! Nodes: ${data.nodes_synced}, Edges: ${data.edges_synced}`)
        fetchCaseGraph(selectedCaseId)
      } else {
        const errJson = await res.json()
        setError(errJson.detail || 'Sync failed.')
      }
    } catch (err) {
      console.error(err)
      setError('Error communicating with sync endpoint.')
    } finally {
      setSyncing(false)
    }
  }

  // Configure d3 force parameters via the imperative ref
  useEffect(() => {
    if (fgRef.current) {
      const linkForce = fgRef.current.d3Force('link') as any
      if (linkForce) {
        linkForce.distance((link: any) => (link.type === 'APPEARED_WITH' ? 220 : 180))
      }
      const chargeForce = fgRef.current.d3Force('charge') as any
      if (chargeForce) {
        chargeForce.strength(-160)
      }
    }
  }, [graphData])

  useEffect(() => {
    if (selectedCaseId) {
      fetchCaseGraph(selectedCaseId)
    }
  }, [selectedCaseId])

  const handleNodeClick = (node: GraphNode) => {
    setSelectedNode(node)
    if (node.label !== 'Case' && node.value) {
      handleCorrelate(node.value)
    }
  }

  const resetGraphView = async () => {
    if (!selectedCaseId) return
    setSelectedNode(null)
    setMessage(null)
    await fetchCaseGraph(selectedCaseId)
    if (fgRef.current) {
      fgRef.current.zoomToFit(400, 40)
      fgRef.current.centerAt(0, 0, 400)
    }
  }

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (searchQuery.trim()) {
      handleCorrelate(searchQuery.trim())
    }
  }

  // Canvas node rendering function with color codes and custom label rendering
  const drawNode = (node: any, ctx: CanvasRenderingContext2D, globalScale: number) => {
    const label = node.value || node.label || node.id
    const fontSize = Math.max(12 / globalScale, 3)
    const color = TYPE_COLORS[node.label] || TYPE_COLORS.Entity

    let radius = node.label === 'Case' ? 8 : 5
    if (node.is_target) radius = 10
    if (node.is_cross_case) radius = 7

    // Draw node glow for cross-case or target nodes
    if (node.is_target || node.is_cross_case || (node.case_ids && node.case_ids.length > 1)) {
      ctx.beginPath()
      ctx.arc(node.x, node.y, radius + 4 / globalScale, 0, 2 * Math.PI, false)
      ctx.fillStyle = node.is_target ? 'rgba(239, 68, 68, 0.3)' : 'rgba(56, 189, 248, 0.35)'
      ctx.fill()
    }

    // Draw main circle
    ctx.beginPath()
    ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI, false)
    ctx.fillStyle = color
    ctx.fill()
    ctx.lineWidth = 1.5 / globalScale
    ctx.strokeStyle = '#020617'
    ctx.stroke()

    // Draw label text
    ctx.font = `${fontSize}px Inter, sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillStyle = '#f8fafc'
    
    // Slight shadow for text readability
    ctx.shadowColor = '#000000'
    ctx.shadowBlur = 4
    ctx.fillText(label, node.x, node.y + radius + fontSize)
    ctx.shadowBlur = 0
  }

  return (
    <div className="flex flex-col h-[calc(100vh-140px)] bg-slate-950 rounded-xl border border-slate-800 overflow-hidden relative">
      
      {/* Top Toolbar */}
      <div className="bg-slate-900/90 border-b border-slate-800 p-4 flex flex-wrap items-center justify-between gap-4 z-10">
        <div className="flex items-center gap-3">
          <h2 className="text-sm font-semibold tracking-wide text-sky-400 uppercase">
            Graph Correlation Engine
          </h2>
          {caseName && (
            <span className="text-xs font-mono bg-slate-800 text-slate-300 px-2 py-0.5 rounded">
              Folder: {caseName}
            </span>
          )}
        </div>

        {/* Search & Sync Actions */}
        <div className="flex items-center gap-3">
          <form onSubmit={handleSearchSubmit} className="flex gap-2">
            <input
              type="text"
              placeholder="Search entity value to correlate across cases..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-sky-500 w-64"
            />
            <button
              type="submit"
              disabled={loading}
              className="bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold px-3 py-1.5 rounded-lg text-xs transition-colors"
            >
              Correlate
            </button>
          </form>

          {selectedCaseId && (
            <button
              onClick={resetGraphView}
              className="bg-slate-800 hover:bg-slate-700 text-slate-200 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors"
            >
              Reset View
            </button>
          )}

          {selectedCaseId && (
            <button
              onClick={handleSyncGraph}
              disabled={syncing}
              className="bg-indigo-600 hover:bg-indigo-500 text-white font-bold px-3 py-1.5 rounded-lg text-xs transition-colors disabled:opacity-50"
            >
              {syncing ? 'Syncing...' : 'Sync Case to Neo4j'}
            </button>
          )}
        </div>
      </div>

      {/* Notifications */}
      {error && (
        <div className="bg-red-950/80 border-b border-red-500/30 text-red-300 px-4 py-2 text-xs sticky z-20">
          ⚠ {error}
        </div>
      )}
      {message && (
        <div className="bg-emerald-950/80 border-b border-emerald-500/30 text-emerald-300 px-4 py-2 text-xs sticky z-20">
          ✓ {message}
        </div>
      )}

      {/* Legend Header */}
      <style>{`
        @keyframes legendFlow {
          0% { transform: translateX(0); }
          50% { transform: translateX(0.8rem); }
          100% { transform: translateX(0); }
        }
      `}</style>
      <div className="bg-slate-900/60 border-b border-slate-800/80 px-4 py-2 text-[11px] text-slate-400">
        <div className="flex flex-wrap items-center gap-4 mb-2">
          <span className="font-semibold text-slate-300 uppercase tracking-wide">Entity Legend</span>
          {Object.entries(TYPE_COLORS).map(([type, color]) => (
            <span key={type} className="inline-flex items-center gap-2">
              <span className="inline-block h-1.5 w-6 rounded-full" style={{ backgroundColor: color }}></span>
              <span>{type}</span>
            </span>
          ))}
        </div>
      </div>

      <div className="bg-slate-900/60 border-b border-slate-800/80 px-4 py-2 text-[11px] text-slate-400">
        <div className="flex flex-wrap items-center gap-4">
          <span className="font-semibold text-slate-300 uppercase tracking-wide">Node Legend</span>
          <span className="inline-flex items-center gap-2">
            <span className="inline-flex h-2.5 w-2.5 rounded-full border border-red-400 bg-red-500/20"></span>
            <span>Target Node</span>
          </span>
          <span className="inline-flex items-center gap-2">
            <span className="inline-flex h-2.5 w-2.5 rounded-full border border-sky-400 bg-sky-500/20"></span>
            <span>Cross-case Node</span>
          </span>
          <span className="inline-flex items-center gap-2">
            <span className="relative inline-flex h-2.5 w-10 items-center">
              <span className="absolute inset-y-1/2 left-0 right-0 h-px bg-slate-500"></span>
              <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-sky-400" style={{ animation: 'legendFlow 1.5s ease-in-out infinite' }}></span>
            </span>
            <span>Directional Link</span>
          </span>
        </div>
        <div className="mt-2 text-xs text-sky-400 font-mono">⚡ Click entity node to correlate across cases</div>
      </div>

      {/* Main Canvas + Side Panel */}
      <div className="flex-1 flex relative overflow-hidden">
        
        {/* Force Graph Canvas */}
        <div className="flex-1 bg-slate-950 relative">
          {loading && (
            <div className="absolute inset-0 bg-slate-950/70 z-20 flex items-center justify-center text-sky-400 font-mono text-xs">
              Fetching Graph Topology...
            </div>
          )}

          {graphData.nodes.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-slate-500 text-xs p-6">
              <div className="text-2xl mb-2">🕸</div>
              <p>No graph nodes found for this view.</p>
              <p className="mt-1 text-slate-600">Upload evidence files or click "Sync Case to Neo4j" to generate graph correlations.</p>
            </div>
          ) : (
            <ForceGraph2D
              ref={fgRef}
              graphData={{
                nodes: graphData.nodes as any,
                links: graphData.edges as any
              }}
              backgroundColor="#020617"
              nodeCanvasObject={drawNode}
              nodePointerAreaPaint={(node: any, color, ctx) => {
                ctx.fillStyle = color
                ctx.beginPath()
                ctx.arc(node.x, node.y, 8, 0, 2 * Math.PI, false)
                ctx.fill()
              }}
              d3VelocityDecay={0.35}
              linkColor={(link: any) => link.type === 'APPEARED_WITH' ? '#a855f7' : '#334155'}
              linkWidth={(link: any) => link.type === 'APPEARED_WITH' ? 2 : 1}
              linkDirectionalParticles={(link: any) => link.type === 'APPEARED_WITH' ? 2 : 0}
              linkDirectionalParticleSpeed={0.005}
              onNodeClick={(node: any) => handleNodeClick(node as GraphNode)}
              cooldownTicks={150}
            />
          )}
        </div>

        {/* Selected Node Details Panel */}
        {selectedNode && (
          <div className="w-80 bg-slate-900 border-l border-slate-800 p-4 flex flex-col gap-4 overflow-y-auto z-10 shadow-xl">
            <div className="flex justify-between items-center border-b border-slate-800 pb-3">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                Node Inspector
              </h3>
              <button
                onClick={() => setSelectedNode(null)}
                className="text-slate-500 hover:text-slate-300 text-xs"
              >
                ✕
              </button>
            </div>

            <div className="space-y-3 text-xs">
              <div>
                <label className="text-[10px] text-slate-500 uppercase tracking-wider block mb-0.5">Type</label>
                <span
                  className="px-2 py-0.5 rounded text-[10px] font-bold inline-block"
                  style={{
                    backgroundColor: `${TYPE_COLORS[selectedNode.label] || '#64748b'}20`,
                    color: TYPE_COLORS[selectedNode.label] || '#94a3b8',
                    border: `1px solid ${TYPE_COLORS[selectedNode.label] || '#64748b'}40`
                  }}
                >
                  {selectedNode.label}
                </span>
              </div>

              <div>
                <label className="text-[10px] text-slate-500 uppercase tracking-wider block mb-0.5">Value</label>
                <div className="font-mono text-slate-200 bg-slate-950 p-2 rounded border border-slate-800 select-all break-all">
                  {selectedNode.value}
                </div>
              </div>

              {selectedNode.first_seen && (
                <div>
                  <label className="text-[10px] text-slate-500 uppercase tracking-wider block mb-0.5">First Seen</label>
                  <div className="font-mono text-slate-400">
                    {new Date(selectedNode.first_seen).toLocaleString()}
                  </div>
                </div>
              )}

              {selectedNode.case_ids && selectedNode.case_ids.length > 0 && (
                <div>
                  <label className="text-[10px] text-slate-500 uppercase tracking-wider block mb-1">
                    Associated Case IDs ({selectedNode.case_ids.length})
                  </label>
                  <div className="flex flex-wrap gap-1.5">
                    {selectedNode.case_ids.map((cid) => (
                      <span
                        key={cid}
                        className={`px-2 py-0.5 rounded text-[10px] font-mono border ${
                          selectedCaseId === cid
                            ? 'bg-sky-950 text-sky-400 border-sky-800'
                            : 'bg-slate-950 text-slate-400 border-slate-800'
                        }`}
                      >
                        Case #{cid}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {selectedNode.case_ids && selectedNode.case_ids.length > 1 && (
                <div className="bg-amber-950/40 border border-amber-500/30 rounded p-2 text-[11px] text-amber-300">
                  ⚡ <strong>Cross-Case Match!</strong> This entity appears across multiple investigation cases.
                </div>
              )}

              {selectedNode.label !== 'Case' && (
                <button
                  onClick={() => handleCorrelate(selectedNode.value)}
                  className="w-full bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold py-2 rounded text-xs transition-colors mt-2"
                >
                  🔍 Correlate Connections
                </button>
              )}
            </div>
          </div>
        )}

      </div>
    </div>
  )
}
