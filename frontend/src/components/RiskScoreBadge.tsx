import React, { useState, useEffect } from 'react'
import { authFetch } from '../utils/authFetch'

interface ContributingFactor {
  indicator: string
  entity_type: string
  reputation_score: number
  is_malicious: boolean
  threat_category: string
}

interface CrossCaseMatch {
  indicator: string
  entity_type: string
  other_cases: number[]
}

interface RiskScoreData {
  case_id: number
  risk_score: number
  severity: 'Low' | 'Medium' | 'High' | 'Critical'
  total_indicators: number
  total_enriched: number
  malicious_count: number
  cross_case_bonus?: number
  cross_case_matches: CrossCaseMatch[]
  contributing_factors: ContributingFactor[]
  message?: string
}

interface RiskScoreBadgeProps {
  caseId: number
  apiUrl: string
  isExpanded?: boolean
  onToggle?: () => void
}

const SEVERITY_STYLES: Record<string, { badge: string; bar: string; text: string }> = {
  Critical: { badge: 'bg-red-950/60 text-red-400 border-red-700/40', bar: 'bg-red-500', text: 'text-red-400' },
  High: { badge: 'bg-orange-950/60 text-orange-400 border-orange-700/40', bar: 'bg-orange-500', text: 'text-orange-400' },
  Medium: { badge: 'bg-amber-950/60 text-amber-400 border-amber-700/40', bar: 'bg-amber-500', text: 'text-amber-400' },
  Low: { badge: 'bg-emerald-950/60 text-emerald-400 border-emerald-700/40', bar: 'bg-emerald-500', text: 'text-emerald-400' },
}

export const RiskScoreBadge: React.FC<RiskScoreBadgeProps> = ({ caseId, apiUrl, isExpanded = false, onToggle }) => {
  const [data, setData] = useState<RiskScoreData | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const fetchScore = async (autoEnrich: boolean = false) => {
    setLoading(true)
    setError(null)
    try {
      const res = await authFetch(`${apiUrl}/cases/${caseId}/risk-score?auto_enrich=${autoEnrich}`)
      if (res.ok) {
        setData(await res.json())
      } else {
        setError('Failed to compute risk score.')
      }
    } catch (err) {
      console.error(err)
      setError('Could not reach backend for risk scoring.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    setData(null)
    // Cheap first load: score against whatever is already cached, no live API calls
    fetchScore(false)
  }, [caseId])

  const style = data ? SEVERITY_STYLES[data.severity] || SEVERITY_STYLES.Low : SEVERITY_STYLES.Low

  return (
    <div className="w-full">
      <div className="flex items-center gap-2 flex-wrap mb-3">
        <button
          onClick={() => onToggle?.()}
          disabled={!data || data.total_enriched === 0}
          className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-slate-950 text-xs font-semibold transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-default"
        >
          {loading ? (
            <span className="animate-pulse">Scoring...</span>
          ) : data ? (
            'Analyse Risk'
          ) : (
            'Analyse Risk'
          )}
        </button>

        {data && data.total_indicators > data.total_enriched && (
          <button
            onClick={() => fetchScore(true)}
            disabled={loading}
            className="text-[10px] text-sky-400 hover:text-sky-300 underline cursor-pointer disabled:opacity-50"
          >
            Enrich remaining {data.total_indicators - data.total_enriched} & rescore
          </button>
        )}

        {error && <span className="text-[10px] text-red-400">{error}</span>}
      </div>

      {data && data.message && (
        <p className="text-[10px] text-slate-500 italic mt-1">{data.message}</p>
      )}

      {isExpanded && data && data.total_enriched > 0 && (
        <div className="mt-2 bg-slate-950/60 border border-slate-800/80 rounded-lg p-3 text-xs w-full">
          <div className="grid grid-cols-3 gap-3 mb-3 text-center">
            <div>
              <div className={`text-lg font-bold ${style.text}`}>{data.risk_score.toFixed(0)}</div>
              <div className="text-[10px] text-slate-500 uppercase tracking-wide">Score</div>
            </div>
            <div>
              <div className="text-lg font-bold text-slate-200">{data.malicious_count}</div>
              <div className="text-[10px] text-slate-500 uppercase tracking-wide">Malicious IOCs</div>
            </div>
            <div>
              <div className="text-lg font-bold text-slate-200">{data.total_enriched}/{data.total_indicators}</div>
              <div className="text-[10px] text-slate-500 uppercase tracking-wide">Enriched</div>
            </div>
          </div>

          {/* Score bar */}
          <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden mb-3">
            <div
              className={`h-full ${style.bar} transition-all`}
              style={{ width: `${Math.min(100, data.risk_score)}%` }}
            />
          </div>

          {data.cross_case_matches.length > 0 && (
            <div className="mb-3">
              <div className="text-[10px] font-semibold uppercase tracking-wide text-indigo-400 mb-1.5">
                ⚡ Cross-Case Risk Signals
              </div>
              <div className="flex flex-col gap-1">
                {data.cross_case_matches.map((m, i) => (
                  <div key={i} className="text-[11px] text-slate-400">
                    <span className="font-mono text-slate-300">{m.indicator}</span> also appears in case(s){' '}
                    <span className="text-indigo-400 font-semibold">{m.other_cases.join(', ')}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div>
            <div className="text-[10px] font-semibold uppercase tracking-wide text-indigo-400 mb-1.5">
              Top Contributing Indicators
            </div>
            <div className="flex flex-col gap-1 max-h-40 overflow-y-auto">
              {data.contributing_factors.map((f, i) => (
                <div key={i} className="flex items-center justify-between text-[11px] gap-2">
                  <span className="font-mono text-slate-400 truncate">{f.indicator}</span>
                  <span className={`shrink-0 px-1.5 py-0.5 rounded text-[10px] font-bold ${
                    f.is_malicious ? 'bg-red-950 text-red-400' : 'bg-slate-800 text-slate-400'
                  }`}>
                    {f.reputation_score.toFixed(0)}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
