import React, { useState, useEffect } from 'react';
import { 
  Shield, 
  Activity, 
  AlertTriangle, 
  CheckSquare, 
  DollarSign, 
  FileText, 
  Clock, 
  Plus, 
  RefreshCw, 
  Layers, 
  User, 
  Search,
  Calendar,
  Key,
  Globe,
  Database
} from 'lucide-react';

const API_BASE = 'http://localhost:8000';

interface Asset {
  id: string;
  class: string;
  identifier: string;
  expiry_date: string;
  days_remaining: number;
  owner: string;
  team: string;
  criticality: string;
  status: string;
  auto_renew?: boolean;
  annual_cost?: number;
  source?: string;
  last_synced_at: string;
}

interface Alert {
  id: string;
  asset_id: string;
  tier: string;
  state: string;
  message: string;
  created_at: string;
  acknowledged_by?: string;
  asset_identifier: string;
  asset_class: string;
}

interface Approval {
  approval_id: string;
  action_id: string;
  asset_id: string;
  asset_identifier: string;
  asset_class: string;
  action_type: string;
  risk_class: string;
  plan: string;
  dry_run_result: string;
  rollback: string;
  created_at: string;
}

interface AuditLog {
  id: number;
  timestamp: string;
  actor: string;
  event: string;
  detail: any;
}

interface CostForecast {
  month: string;
  cost: number;
  asset_count: number;
}

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [userRole, setUserRole] = useState('admin');
  const [userEmail, setUserEmail] = useState('admin@example.com');
  const [assets, setAssets] = useState<Asset[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [forecasts, setForecasts] = useState<CostForecast[]>([]);
  const [totalForecastCost, setTotalForecastCost] = useState(0);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  
  // Search & Filter
  const [searchTerm, setSearchTerm] = useState('');
  const [classFilter, setClassFilter] = useState('all');
  
  // Onboard modal
  const [showOnboardModal, setShowOnboardModal] = useState(false);
  const [newAsset, setNewAsset] = useState({
    class: 'ssl_cert',
    identifier: '',
    expiry_date: '',
    owner: '',
    team: '',
    criticality: 'medium',
    auto_renew: true,
    annual_cost: 0,
    source: 'user-dashboard'
  });

  // Action / Approval Modal
  const [activeApproval, setActiveApproval] = useState<Approval | null>(null);
  const [approvalComment, setApprovalComment] = useState('');

  const headers = {
    'X-User-Email': userEmail,
    'X-User-Role': userRole,
    'Content-Type': 'application/json'
  };

  const fetchAll = async () => {
    try {
      // Fetch assets
      const assetsRes = await fetch(`${API_BASE}/v1/assets`, { headers });
      if (assetsRes.ok) {
        const data = await assetsRes.json();
        setAssets(data.items);
      }

      // Fetch alerts
      const alertsRes = await fetch(`${API_BASE}/v1/alerts`, { headers });
      if (alertsRes.ok) {
        const data = await alertsRes.json();
        setAlerts(data);
      }

      // Fetch approvals
      const approvalsRes = await fetch(`${API_BASE}/v1/approvals`, { headers });
      if (approvalsRes.ok) {
        const data = await approvalsRes.json();
        setApprovals(data);
      }

      // Fetch audit logs (only if admin)
      if (userRole === 'admin') {
        const auditRes = await fetch(`${API_BASE}/v1/reports/audit`, { headers });
        if (auditRes.ok) {
          const data = await auditRes.json();
          setAuditLogs(data);
        }
      }

      // Fetch cost forecast (only if finance_read or admin)
      if (userRole === 'admin' || userRole === 'finance_read') {
        const forecastRes = await fetch(`${API_BASE}/v1/forecast/costs`, { headers });
        if (forecastRes.ok) {
          const data = await forecastRes.json();
          setForecasts(data.items);
          setTotalForecastCost(data.total_forecast_cost);
        }
      }
    } catch (e) {
      console.error("API error", e);
    }
  };

  useEffect(() => {
    fetchAll();
  }, [userRole, userEmail]);

  const handleSweep = async () => {
    try {
      const res = await fetch(`${API_BASE}/v1/sweep`, { method: 'POST', headers });
      if (res.ok) {
        alert("Daily sweep & policy evaluations executed successfully!");
        fetchAll();
      }
    } catch (e) {
      alert("Failed to execute sweep.");
    }
  };

  const handleAcknowledgeAlert = async (alertId: string) => {
    try {
      const res = await fetch(`${API_BASE}/v1/alerts/${alertId}/acknowledge`, { 
        method: 'POST', 
        headers 
      });
      if (res.ok) {
        fetchAll();
      }
    } catch (e) {
      alert("Acknowledge action failed.");
    }
  };

  const handleOnboardAsset = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await fetch(`${API_BASE}/v1/assets`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          class: newAsset.class,
          identifier: newAsset.identifier,
          expiry_date: newAsset.expiry_date,
          owner: newAsset.owner,
          team: newAsset.team,
          criticality: newAsset.criticality,
          auto_renew: newAsset.auto_renew,
          annual_cost: Number(newAsset.annual_cost),
          source: newAsset.source
        })
      });
      if (res.ok) {
        setShowOnboardModal(false);
        setNewAsset({
          class: 'ssl_cert',
          identifier: '',
          expiry_date: '',
          owner: '',
          team: '',
          criticality: 'medium',
          auto_renew: true,
          annual_cost: 0,
          source: 'user-dashboard'
        });
        fetchAll();
      } else {
        const error = await res.json();
        alert(error.detail || "Validation failed.");
      }
    } catch (e) {
      alert("Network error onboarding asset.");
    }
  };

  const handleDecision = async (decision: 'approve' | 'reject') => {
    if (!activeApproval) return;
    try {
      const res = await fetch(`${API_BASE}/v1/approvals/${activeApproval.approval_id}/decision`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          decision,
          comment: approvalComment
        })
      });
      if (res.ok) {
        setActiveApproval(null);
        setApprovalComment('');
        fetchAll();
      } else {
        const error = await res.json();
        alert(error.detail || "Action rejected by server.");
      }
    } catch (e) {
      alert("Network error recording decision.");
    }
  };

  const filteredAssets = assets.filter(asset => {
    const matchesSearch = asset.identifier.toLowerCase().includes(searchTerm.toLowerCase()) || 
                          asset.owner.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesClass = classFilter === 'all' || asset.class === classFilter;
    return matchesSearch && matchesClass;
  });

  const getHeatmapCounts = () => {
    const counts = { critical: 0, urgent: 0, warning: 0, ok: 0 };
    assets.forEach(a => {
      if (a.status === 'critical' || a.status === 'expired') counts.critical++;
      else if (a.status === 'urgent') counts.urgent++;
      else if (a.status === 'warning') counts.warning++;
      else counts.ok++;
    });
    return counts;
  };

  const counts = getHeatmapCounts();

  return (
    <div className="dashboard-container animate-fade">
      {/* Sidebar */}
      <aside className="sidebar glass">
        <div>
          <div className="logo-container">
            <div className="logo-icon">
              <Shield className="text-white" size={18} />
            </div>
            <span className="logo-text">Sentinel</span>
          </div>

          <ul className="nav-links">
            <li 
              className={`nav-item ${activeTab === 'dashboard' ? 'active' : ''}`}
              onClick={() => setActiveTab('dashboard')}
            >
              <Activity className="nav-icon" /> Dashboard
            </li>
            <li 
              className={`nav-item ${activeTab === 'assets' ? 'active' : ''}`}
              onClick={() => setActiveTab('assets')}
            >
              <Layers className="nav-icon" /> Asset Inventory
            </li>
            <li 
              className={`nav-item ${activeTab === 'alerts' ? 'active' : ''}`}
              onClick={() => setActiveTab('alerts')}
            >
              <AlertTriangle className="nav-icon" /> Alerts Feed
              {alerts.filter(a => a.state === 'open').length > 0 && (
                <span style={{marginLeft: 'auto', background: 'var(--color-urgent)', color: '#fff', fontSize: '0.7rem', padding: '1px 6px', borderRadius: '10px'}}>
                  {alerts.filter(a => a.state === 'open').length}
                </span>
              )}
            </li>
            <li 
              className={`nav-item ${activeTab === 'approvals' ? 'active' : ''}`}
              onClick={() => setActiveTab('approvals')}
            >
              <CheckSquare className="nav-icon" /> Approvals
              {approvals.length > 0 && (
                <span style={{marginLeft: 'auto', background: 'var(--primary)', color: '#fff', fontSize: '0.7rem', padding: '1px 6px', borderRadius: '10px'}}>
                  {approvals.length}
                </span>
              )}
            </li>
            {(userRole === 'admin' || userRole === 'finance_read') && (
              <li 
                className={`nav-item ${activeTab === 'forecast' ? 'active' : ''}`}
                onClick={() => setActiveTab('forecast')}
              >
                <DollarSign className="nav-icon" /> Cost Forecast
              </li>
            )}
            {userRole === 'admin' && (
              <li 
                className={`nav-item ${activeTab === 'audit' ? 'active' : ''}`}
                onClick={() => setActiveTab('audit')}
              >
                <Clock className="nav-icon" /> Audit Trail
              </li>
            )}
          </ul>
        </div>

        {/* Identity selector for testing roles */}
        <div style={{borderTop: '1px solid var(--border-light)', paddingTop: '1.5rem'}}>
          <div className="form-group">
            <label className="form-label" style={{display: 'flex', alignItems: 'center', gap: '4px'}}>
              <User size={12} /> Simulate Identity
            </label>
            <select 
              className="form-input" 
              value={`${userEmail}:${userRole}`}
              onChange={(e) => {
                const [email, role] = e.target.value.split(':');
                setUserEmail(email);
                setUserRole(role);
              }}
              style={{fontSize: '0.8rem', padding: '0.5rem'}}
            >
              <option value="admin@example.com:admin">Admin (All Access)</option>
              <option value="alice@example.com:owner">Alice (Platform Owner)</option>
              <option value="charlie@example.com:owner">Charlie (Payments Owner)</option>
              <option value="finance-read@example.com:finance_read">Finance (Read Cost Only)</option>
              <option value="viewer@example.com:viewer">Viewer (Read Only)</option>
            </select>
          </div>
        </div>
      </aside>

      {/* Main Panel */}
      <main className="main-content">
        <header className="header-bar">
          <div>
            <h1 style={{fontSize: '2rem', fontWeight: 800}}>Renewal Sentinel</h1>
            <p style={{color: 'var(--text-muted)', fontSize: '0.95rem'}}>Continuous expiry compliance dashboard</p>
          </div>

          <div style={{display: 'flex', gap: '1rem'}}>
            <button className="btn btn-secondary" onClick={handleSweep} style={{display: 'flex', alignItems: 'center', gap: '8px'}}>
              <RefreshCw size={14} /> Run Sweep
            </button>
            <button className="btn btn-primary" onClick={() => setShowOnboardModal(true)} style={{display: 'flex', alignItems: 'center', gap: '8px'}}>
              <Plus size={14} /> Onboard Asset
            </button>
          </div>
        </header>

        {/* Tab content: Dashboard */}
        {activeTab === 'dashboard' && (
          <div className="animate-fade">
            {/* Heatmap Widget */}
            <section className="heatmap-widget glass">
              <h2 style={{fontSize: '1.1rem', fontWeight: 600, marginBottom: '0.25rem'}}>Days-to-Expiry Risk Matrix</h2>
              <p style={{color: 'var(--text-muted)', fontSize: '0.85rem', marginBottom: '1.25rem'}}>Real-time state breakdown of tracked estate</p>
              
              <div className="heatmap-grid">
                <div className="heatmap-bucket critical">
                  <span style={{fontSize: '0.85rem', fontWeight: 600, color: 'var(--color-critical)'}}>CRITICAL / EXPIRED</span>
                  <span style={{fontSize: '2rem', fontWeight: 800}}>{counts.critical}</span>
                  <span style={{fontSize: '0.75rem', color: 'var(--text-muted)'}}>&le; 14 days or expired</span>
                </div>
                <div className="heatmap-bucket urgent">
                  <span style={{fontSize: '0.85rem', fontWeight: 600, color: 'var(--color-urgent)'}}>URGENT</span>
                  <span style={{fontSize: '2rem', fontWeight: 800}}>{counts.urgent}</span>
                  <span style={{fontSize: '0.75rem', color: 'var(--text-muted)'}}>&le; 30 days remaining</span>
                </div>
                <div className="heatmap-bucket warning">
                  <span style={{fontSize: '0.85rem', fontWeight: 600, color: 'var(--color-warning)'}}>WARNING</span>
                  <span style={{fontSize: '2rem', fontWeight: 800}}>{counts.warning}</span>
                  <span style={{fontSize: '0.75rem', color: 'var(--text-muted)'}}>&le; 90 days / auto-renew off</span>
                </div>
                <div className="heatmap-bucket ok">
                  <span style={{fontSize: '0.85rem', fontWeight: 600, color: 'var(--color-ok)'}}>COMPLIANT</span>
                  <span style={{fontSize: '2rem', fontWeight: 800}}>{counts.ok}</span>
                  <span style={{fontSize: '0.75rem', color: 'var(--text-muted)'}}>&gt; 90 days and healthy</span>
                </div>
              </div>
            </section>

            {/* Quick Stats Grid */}
            <div className="stats-grid">
              <div className="stat-card glass">
                <div>
                  <p style={{color: 'var(--text-muted)', fontSize: '0.85rem'}}>Total Tracked Assets</p>
                  <h3 style={{fontSize: '1.75rem', fontWeight: 700}}>{assets.length}</h3>
                </div>
                <Database size={24} className="text-indigo-500" />
              </div>
              <div className="stat-card glass">
                <div>
                  <p style={{color: 'var(--text-muted)', fontSize: '0.85rem'}}>Open Alerts</p>
                  <h3 style={{fontSize: '1.75rem', fontWeight: 700, color: 'var(--color-urgent)'}}>
                    {alerts.filter(a => a.state === 'open').length}
                  </h3>
                </div>
                <AlertTriangle size={24} style={{color: 'var(--color-urgent)'}} />
              </div>
              <div className="stat-card glass">
                <div>
                  <p style={{color: 'var(--text-muted)', fontSize: '0.85rem'}}>Pending Approvals</p>
                  <h3 style={{fontSize: '1.75rem', fontWeight: 700, color: 'var(--primary)'}}>{approvals.length}</h3>
                </div>
                <CheckSquare size={24} style={{color: 'var(--primary)'}} />
              </div>
            </div>

            {/* Recent Open Alerts and Approvals */}
            <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem'}}>
              {/* Approvals */}
              <div className="glass" style={{padding: '1.5rem'}}>
                <h3 style={{fontSize: '1.1rem', fontWeight: 600, marginBottom: '1rem'}}>Pending Approvals Queue</h3>
                {approvals.length === 0 ? (
                  <p style={{color: 'var(--text-dark)', fontSize: '0.9rem'}}>No pending actions awaiting approval.</p>
                ) : (
                  <div style={{display: 'flex', flexDirection: 'column', gap: '0.75rem'}}>
                    {approvals.map(appr => (
                      <div key={appr.approval_id} style={{background: 'rgba(255,255,255,0.02)', border: '1px solid var(--border-light)', borderRadius: '10px', padding: '1rem'}}>
                        <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem'}}>
                          <span className="badge badge-warning">{appr.asset_class}</span>
                          <span style={{fontSize: '0.75rem', color: 'var(--text-muted)'}}>{appr.risk_class.toUpperCase()} RISK</span>
                        </div>
                        <h4 style={{fontSize: '0.95rem', fontWeight: 600, marginBottom: '0.25rem'}}>{appr.asset_identifier}</h4>
                        <p style={{color: 'var(--text-muted)', fontSize: '0.8rem', marginBottom: '0.75rem'}}>{appr.action_type.replace(/_/g, ' ')}</p>
                        <button className="btn btn-primary" onClick={() => setActiveApproval(appr)} style={{fontSize: '0.75rem', padding: '0.4rem 0.8rem'}}>
                          Review Plan
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Alerts */}
              <div className="glass" style={{padding: '1.5rem'}}>
                <h3 style={{fontSize: '1.1rem', fontWeight: 600, marginBottom: '1rem'}}>Active Alert Inbox</h3>
                {alerts.filter(a => a.state === 'open' || a.state === 'escalated').length === 0 ? (
                  <p style={{color: 'var(--text-dark)', fontSize: '0.9rem'}}>No open alerts.</p>
                ) : (
                  <div style={{display: 'flex', flexDirection: 'column', gap: '0.75rem'}}>
                    {alerts.filter(a => a.state === 'open' || a.state === 'escalated').map(a => (
                      <div key={a.id} style={{background: 'rgba(255,255,255,0.02)', border: '1px solid var(--border-light)', borderRadius: '10px', padding: '1rem'}}>
                        <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem'}}>
                          <span className={`badge ${
                            a.tier === 'CRITICAL' ? 'badge-critical' : 
                            a.tier === 'URGENT' ? 'badge-urgent' : 'badge-warning'
                          }`}>{a.tier}</span>
                          <span style={{fontSize: '0.75rem', color: 'var(--text-muted)'}}>
                            {a.state === 'escalated' ? 'ESCALATED' : 'OPEN'}
                          </span>
                        </div>
                        <h4 style={{fontSize: '0.95rem', fontWeight: 600, marginBottom: '0.25rem'}}>{a.asset_identifier}</h4>
                        <p style={{color: 'var(--text-muted)', fontSize: '0.85rem', marginBottom: '0.75rem'}}>{a.message}</p>
                        <div style={{display: 'flex', gap: '0.5rem'}}>
                          <button className="btn btn-secondary" onClick={() => handleAcknowledgeAlert(a.id)} style={{fontSize: '0.75rem', padding: '0.4rem 0.8rem'}}>
                            Acknowledge
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Tab content: Asset Inventory */}
        {activeTab === 'assets' && (
          <div className="glass animate-fade" style={{padding: '1.5rem'}}>
            <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: '1.5rem', gap: '1rem', flexWrap: 'wrap'}}>
              <div style={{display: 'flex', gap: '1rem', flex: 1}}>
                <div style={{position: 'relative', flex: 1, maxWidth: '400px'}}>
                  <Search style={{position: 'absolute', left: '10px', top: '10px', color: 'var(--text-muted)'}} size={16} />
                  <input 
                    type="text" 
                    placeholder="Search by identifier or owner..." 
                    className="form-input" 
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                    style={{paddingLeft: '36px', width: '100%'}}
                  />
                </div>
                <select 
                  className="form-input" 
                  value={classFilter} 
                  onChange={(e) => setClassFilter(e.target.value)}
                  style={{maxWidth: '180px'}}
                >
                  <option value="all">All Classes</option>
                  <option value="ssl_cert">SSL Certs</option>
                  <option value="domain">Domains</option>
                  <option value="api_key">API Keys</option>
                  <option value="contract">Contracts</option>
                  <option value="license">Licenses</option>
                </select>
              </div>
            </div>

            <div className="card-table-wrapper">
              <table className="sentinel-table">
                <thead>
                  <tr>
                    <th>Class</th>
                    <th>Identifier</th>
                    <th>Expiry Date</th>
                    <th>Days Remaining</th>
                    <th>Owner</th>
                    <th>Team</th>
                    <th>Criticality</th>
                    <th>Status</th>
                    { (userRole === 'admin' || userRole === 'finance_read') && <th>Annual Cost</th> }
                  </tr>
                </thead>
                <tbody>
                  {filteredAssets.length === 0 ? (
                    <tr>
                      <td colSpan={9} style={{textAlign: 'center', color: 'var(--text-dark)'}}>No assets matching filters.</td>
                    </tr>
                  ) : (
                    filteredAssets.map(asset => (
                      <tr key={asset.id}>
                        <td>
                          <span style={{display: 'flex', alignItems: 'center', gap: '6px'}}>
                            {asset.class === 'ssl_cert' && <Shield size={14} className="text-indigo-400" />}
                            {asset.class === 'domain' && <Globe size={14} className="text-blue-400" />}
                            {asset.class === 'api_key' && <Key size={14} className="text-purple-400" />}
                            {asset.class === 'contract' && <FileText size={14} className="text-amber-400" />}
                            {asset.class === 'license' && <Calendar size={14} className="text-emerald-400" />}
                            <span style={{fontSize: '0.8rem', textTransform: 'capitalize'}}>{asset.class.replace('_', ' ')}</span>
                          </span>
                        </td>
                        <td style={{fontFamily: 'var(--font-mono)', fontSize: '0.85rem'}}>{asset.identifier}</td>
                        <td>{asset.expiry_date}</td>
                        <td style={{fontWeight: 600, color: asset.days_remaining <= 14 ? 'var(--color-critical)' : asset.days_remaining <= 30 ? 'var(--color-urgent)' : 'var(--text-main)'}}>
                          {asset.days_remaining} d
                        </td>
                        <td>{asset.owner}</td>
                        <td>{asset.team || '—'}</td>
                        <td>
                          <span style={{fontSize: '0.75rem', fontWeight: 600, textTransform: 'uppercase'}}>{asset.criticality}</span>
                        </td>
                        <td>
                          <span className={`badge ${
                            asset.status === 'ok' ? 'badge-ok' : 
                            asset.status === 'warning' ? 'badge-warning' : 
                            asset.status === 'urgent' ? 'badge-urgent' : 
                            asset.status === 'critical' || asset.status === 'expired' ? 'badge-critical' : 'badge-security'
                          }`}>{asset.status}</span>
                        </td>
                        { (userRole === 'admin' || userRole === 'finance_read') && (
                          <td style={{fontWeight: 600}}>
                            {asset.annual_cost ? `S$ ${asset.annual_cost.toLocaleString()}` : '—'}
                          </td>
                        ) }
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Tab content: Alerts Feed */}
        {activeTab === 'alerts' && (
          <div className="glass animate-fade" style={{padding: '1.5rem'}}>
            <h3 style={{fontSize: '1.1rem', fontWeight: 600, marginBottom: '1rem'}}>System Alerts Feed</h3>
            <div className="card-table-wrapper">
              <table className="sentinel-table">
                <thead>
                  <tr>
                    <th>Asset</th>
                    <th>Tier</th>
                    <th>Message</th>
                    <th>Created At</th>
                    <th>Status</th>
                    <th>Acknowledged By</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {alerts.length === 0 ? (
                    <tr>
                      <td colSpan={7} style={{textAlign: 'center', color: 'var(--text-dark)'}}>No alerts logged.</td>
                    </tr>
                  ) : (
                    alerts.map(a => (
                      <tr key={a.id}>
                        <td style={{fontWeight: 600}}>{a.asset_identifier}</td>
                        <td>
                          <span className={`badge ${
                            a.tier === 'CRITICAL' ? 'badge-critical' : 
                            a.tier === 'URGENT' ? 'badge-urgent' : 'badge-warning'
                          }`}>{a.tier}</span>
                        </td>
                        <td>{a.message}</td>
                        <td>{new Date(a.created_at).toLocaleString()}</td>
                        <td>
                          <span style={{fontSize: '0.75rem', fontWeight: 600, textTransform: 'uppercase'}}>{a.state}</span>
                        </td>
                        <td>{a.acknowledged_by || '—'}</td>
                        <td>
                          {a.state === 'open' || a.state === 'escalated' ? (
                            <button className="btn btn-secondary" onClick={() => handleAcknowledgeAlert(a.id)} style={{fontSize: '0.75rem', padding: '0.3rem 0.6rem'}}>
                              Ack
                            </button>
                          ) : (
                            <span style={{color: 'var(--text-dark)', fontSize: '0.8rem'}}>Resolved</span>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Tab content: Approvals */}
        {activeTab === 'approvals' && (
          <div className="glass animate-fade" style={{padding: '1.5rem'}}>
            <h3 style={{fontSize: '1.1rem', fontWeight: 600, marginBottom: '1rem'}}>Action Approvals Queue</h3>
            {approvals.length === 0 ? (
              <p style={{color: 'var(--text-dark)', fontSize: '0.9rem'}}>No pending action plans require approval.</p>
            ) : (
              <div style={{display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(350px, 1fr))', gap: '1.5rem'}}>
                {approvals.map(appr => (
                  <div key={appr.approval_id} style={{background: 'rgba(255,255,255,0.02)', border: '1px solid var(--border-light)', borderRadius: '12px', padding: '1.5rem'}}>
                    <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: '0.75rem'}}>
                      <span className="badge badge-security">{appr.asset_class.replace('_', ' ')}</span>
                      <span style={{fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600}}>{appr.risk_class.toUpperCase()} RISK</span>
                    </div>
                    <h4 style={{fontSize: '1.1rem', fontWeight: 700, marginBottom: '0.25rem'}}>{appr.asset_identifier}</h4>
                    <p style={{color: 'var(--text-muted)', fontSize: '0.85rem', marginBottom: '1rem'}}>{appr.action_type.replace(/_/g, ' ')}</p>
                    
                    <div style={{background: 'rgba(0,0,0,0.2)', padding: '0.75rem', borderRadius: '6px', fontSize: '0.8rem', fontFamily: 'var(--font-mono)', marginBottom: '1rem', whiteSpace: 'pre-wrap'}}>
                      <strong>Execution Plan:</strong><br />
                      {appr.plan}
                    </div>

                    <button className="btn btn-primary" onClick={() => setActiveApproval(appr)} style={{width: '100%'}}>
                      Review & Decide
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Tab content: Cost Forecast */}
        {activeTab === 'forecast' && (
          <div className="glass animate-fade" style={{padding: '1.5rem'}}>
            <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem'}}>
              <div>
                <h3 style={{fontSize: '1.1rem', fontWeight: 600}}>12-Month Renewal Forecast</h3>
                <p style={{color: 'var(--text-muted)', fontSize: '0.85rem'}}>Estimated upcoming subscription/registrar spend</p>
              </div>
              <div style={{background: 'var(--color-ok-glow)', border: '1px solid rgba(16,185,129,0.3)', padding: '0.75rem 1.25rem', borderRadius: '10px'}}>
                <span style={{fontSize: '0.75rem', color: 'var(--text-muted)', display: 'block'}}>Total Cost Forecast</span>
                <span style={{fontSize: '1.5rem', fontWeight: 700, color: 'var(--color-ok)'}}>S$ {totalForecastCost.toLocaleString()}</span>
              </div>
            </div>

            <div className="card-table-wrapper">
              <table className="sentinel-table">
                <thead>
                  <tr>
                    <th>Month</th>
                    <th>Assets Renewing</th>
                    <th>Forecasted Cost</th>
                  </tr>
                </thead>
                <tbody>
                  {forecasts.map((f, index) => (
                    <tr key={index}>
                      <td style={{fontWeight: 600}}>{f.month}</td>
                      <td>{f.asset_count} assets</td>
                      <td style={{fontWeight: 700, color: f.cost > 0 ? 'var(--text-main)' : 'var(--text-dark)'}}>
                        S$ {f.cost.toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Tab content: Audit Trail */}
        {activeTab === 'audit' && (
          <div className="glass animate-fade" style={{padding: '1.5rem'}}>
            <h3 style={{fontSize: '1.1rem', fontWeight: 600, marginBottom: '1rem'}}>System Audit Logs</h3>
            <div className="card-table-wrapper">
              <table className="sentinel-table">
                <thead>
                  <tr>
                    <th>Timestamp</th>
                    <th>Actor</th>
                    <th>Event</th>
                    <th>Details</th>
                  </tr>
                </thead>
                <tbody>
                  {auditLogs.length === 0 ? (
                    <tr>
                      <td colSpan={4} style={{textAlign: 'center', color: 'var(--text-dark)'}}>No logs recorded.</td>
                    </tr>
                  ) : (
                    auditLogs.map(log => (
                      <tr key={log.id}>
                        <td>{new Date(log.timestamp).toLocaleString()}</td>
                        <td style={{fontFamily: 'var(--font-mono)', fontSize: '0.8rem'}}>{log.actor}</td>
                        <td>
                          <span className="badge badge-ok" style={{background: 'rgba(255,255,255,0.04)', color: 'var(--text-main)'}}>
                            {log.event}
                          </span>
                        </td>
                        <td style={{fontSize: '0.8rem', fontFamily: 'var(--font-mono)', color: 'var(--text-muted)'}}>
                          {JSON.stringify(log.detail)}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </main>

      {/* Onboard Asset Modal */}
      {showOnboardModal && (
        <div style={{position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.7)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 100}}>
          <div className="glass animate-fade" style={{width: '90%', maxWidth: '500px', padding: '2rem'}}>
            <h3 style={{fontSize: '1.25rem', fontWeight: 700, marginBottom: '1.5rem'}}>Onboard New Asset</h3>
            <form onSubmit={handleOnboardAsset}>
              <div className="form-group">
                <label className="form-label">Asset Class</label>
                <select 
                  className="form-input" 
                  value={newAsset.class}
                  onChange={e => setNewAsset({...newAsset, class: e.target.value})}
                >
                  <option value="ssl_cert">SSL/TLS Certificate</option>
                  <option value="domain">Domain Registration</option>
                  <option value="api_key">API Key / Secret</option>
                  <option value="contract">Vendor Contract</option>
                  <option value="license">Software License</option>
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Identifier (e.g. Hostname, Domain name, Key name, Contract ID)</label>
                <input 
                  type="text" 
                  className="form-input" 
                  placeholder="e.g. api.example.com"
                  required
                  value={newAsset.identifier}
                  onChange={e => setNewAsset({...newAsset, identifier: e.target.value})}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Expiry Date</label>
                <input 
                  type="date" 
                  className="form-input" 
                  required
                  value={newAsset.expiry_date}
                  onChange={e => setNewAsset({...newAsset, expiry_date: e.target.value})}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Owner Email / Team Handle</label>
                <input 
                  type="text" 
                  className="form-input" 
                  placeholder="e.g. alice@example.com"
                  required
                  value={newAsset.owner}
                  onChange={e => setNewAsset({...newAsset, owner: e.target.value})}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Team Department</label>
                <input 
                  type="text" 
                  className="form-input" 
                  placeholder="e.g. Platform"
                  value={newAsset.team}
                  onChange={e => setNewAsset({...newAsset, team: e.target.value})}
                />
              </div>

              <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem'}}>
                <div className="form-group">
                  <label className="form-label">Criticality</label>
                  <select 
                    className="form-input" 
                    value={newAsset.criticality}
                    onChange={e => setNewAsset({...newAsset, criticality: e.target.value})}
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="critical">Critical</option>
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Annual Cost (SGD)</label>
                  <input 
                    type="number" 
                    className="form-input" 
                    value={newAsset.annual_cost}
                    onChange={e => setNewAsset({...newAsset, annual_cost: Number(e.target.value)})}
                  />
                </div>
              </div>

              <div style={{display: 'flex', gap: '1rem', marginTop: '1.5rem'}}>
                <button type="submit" className="btn btn-primary" style={{flex: 1}}>Submit</button>
                <button type="button" className="btn btn-secondary" onClick={() => setShowOnboardModal(false)} style={{flex: 1}}>Cancel</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Approval Decision Modal */}
      {activeApproval && (
        <div style={{position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.7)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 100}}>
          <div className="glass animate-fade" style={{width: '90%', maxWidth: '600px', padding: '2rem'}}>
            <h3 style={{fontSize: '1.25rem', fontWeight: 700, marginBottom: '1.5rem'}}>Approve Action Plan</h3>
            <div style={{display: 'flex', flexDirection: 'column', gap: '1rem', marginBottom: '1.5rem'}}>
              <div>
                <span className="badge badge-warning">{activeApproval.asset_class}</span>
                <h4 style={{fontSize: '1.1rem', fontWeight: 700, marginTop: '0.25rem'}}>{activeApproval.asset_identifier}</h4>
              </div>

              <div style={{background: 'rgba(0,0,0,0.2)', padding: '1rem', borderRadius: '8px'}}>
                <h5 style={{fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.5rem'}}>Proposed Action Plan</h5>
                <pre style={{fontSize: '0.8rem', fontFamily: 'var(--font-mono)', whiteSpace: 'pre-wrap'}}>{activeApproval.plan}</pre>
              </div>

              <div style={{background: 'rgba(0,0,0,0.2)', padding: '1rem', borderRadius: '8px'}}>
                <h5 style={{fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.5rem'}}>Dry Run Result</h5>
                <pre style={{fontSize: '0.8rem', fontFamily: 'var(--font-mono)', whiteSpace: 'pre-wrap'}}>{activeApproval.dry_run_result}</pre>
              </div>

              <div style={{background: 'rgba(0,0,0,0.2)', padding: '1rem', borderRadius: '8px'}}>
                <h5 style={{fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.5rem'}}>Rollback Plan</h5>
                <pre style={{fontSize: '0.8rem', fontFamily: 'var(--font-mono)', whiteSpace: 'pre-wrap'}}>{activeApproval.rollback}</pre>
              </div>

              <div className="form-group">
                <label className="form-label">Review Comment</label>
                <input 
                  type="text" 
                  className="form-input" 
                  placeholder="Provide approval / rejection notes..."
                  value={approvalComment}
                  onChange={e => setApprovalComment(e.target.value)}
                />
              </div>
            </div>

            <div style={{display: 'flex', gap: '1rem'}}>
              <button className="btn btn-primary" onClick={() => handleDecision('approve')} style={{flex: 1, background: 'var(--color-ok)'}}>Approve & Execute</button>
              <button className="btn btn-secondary" onClick={() => handleDecision('reject')} style={{flex: 1, background: 'var(--color-urgent)'}}>Reject</button>
              <button className="btn btn-secondary" onClick={() => { setActiveApproval(null); setApprovalComment(''); }} style={{flex: 1}}>Cancel</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
