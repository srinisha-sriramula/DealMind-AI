
import React, { useEffect, useMemo, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  Activity, ArrowUpRight, BrainCircuit, Building2, Check,
  ChevronRight, CircleDollarSign, Clock3, Database, FileText,
  Lightbulb, Mail, Plus, RefreshCw, Search, Sparkles,
  Target, Users, X
} from 'lucide-react';

const API = 'http://127.0.0.1:8000/api';

async function request(path, options = {}) {
  const response = await fetch(`${API}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(data.detail || `Request failed (${response.status})`);
  }

  return data;
}

const money = (value) =>
  new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0
  }).format(value || 0);

// Count the words entered in a text field.
function countWords(text) {
  return text.trim() ? text.trim().split(/\s+/).length : 0;
}

// Keep text within the specified word limit.
function limitWords(text, maxWords) {
  const words = text.match(/\S+/g) || [];
  return words.length > maxWords ? words.slice(0, maxWords).join(' ') : text;
}

function WordCounter({ value, max }) {
  const count = countWords(value);
  return (
    <small
      style={{
        display: 'block',
        textAlign: 'right',
        color: '#8b8fa3',
        fontSize: '12px',
        marginTop: '5px',
        marginBottom: '10px'
      }}
    >
      {count} / {max} words
    </small>
  );
}

function App() {
  const [prospects, setProspects] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [health, setHealth] = useState(null);
  const [query, setQuery] = useState('');
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [panel, setPanel] = useState('overview');
  const [aiResult, setAiResult] = useState(null);
  const [aiTitle, setAiTitle] = useState('');

  const [newProspect, setNewProspect] = useState({
    name: '',
    company: '',
    role: 'Decision Maker',
    email: '',
    deal_value: ''
  });

  const [newInteraction, setNewInteraction] = useState({
    notes: '',
    objection: '',
    next_step: ''
  });

  const [outcome, setOutcome] = useState({
    outcome: 'won',
    strategy_used: '',
    notes: ''
  });

  const [crossDeal, setCrossDeal] = useState(
    'A new prospect says our annual subscription is too expensive and asks for more flexible payment terms.'
  );

  const [showProspectForm, setShowProspectForm] = useState(false);

  const selected =
    prospects.find(p => p.id === selectedId) || prospects[0] || null;

  const filtered = useMemo(
    () =>
      prospects.filter(p =>
        `${p.name} ${p.company}`.toLowerCase().includes(query.toLowerCase())
      ),
    [prospects, query]
  );

  const totalValue = prospects.reduce(
    (sum, p) => sum + Number(p.deal_value || 0),
    0
  );

  const won = prospects.filter(p => p.stage === 'Won').length;

  async function load() {
    try {
      const [people, status] = await Promise.all([
        request('/prospects'),
        request('/health')
      ]);

      setProspects(people);
      setHealth(status);

      if (!selectedId && people.length) {
        setSelectedId(people[0].id);
      }

      if (
        selectedId &&
        !people.some(p => p.id === selectedId) &&
        people.length
      ) {
        setSelectedId(people[0].id);
      }

      setError('');
    } catch (e) {
      setError(`${e.message}. Start the backend and refresh.`);
    }
  }

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    setAiResult(null);
  }, [selectedId]);

  async function run(action, title, body = {}) {
    if (!selected) return;

    setBusy(true);
    setError('');
    setNotice('');
    setAiResult(null);

    try {
      const result = await request(
        `/prospects/${selected.id}/${action}`,
        {
          method: 'POST',
          body: JSON.stringify(body)
        }
      );

      setAiTitle(title);
      setAiResult(result);
      setNotice('Completed successfully.');

      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function addProspect(e) {
    e.preventDefault();
    setBusy(true);
    setError('');

    try {
      const p = await request('/prospects', {
        method: 'POST',
        body: JSON.stringify({
          ...newProspect,
          deal_value: Number(newProspect.deal_value || 0)
        })
      });

      setNewProspect({
        name: '',
        company: '',
        role: 'Decision Maker',
        email: '',
        deal_value: ''
      });

      setShowProspectForm(false);
      await load();
      setSelectedId(p.id);
      setNotice(
        'Customer added. Add a call interaction to start building memory.'
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function addInteraction(e) {
    e.preventDefault();
    if (!selected) return;

    setBusy(true);
    setError('');
    setNotice('');

    try {
      const result = await request(
        `/prospects/${selected.id}/interactions`,
        {
          method: 'POST',
          body: JSON.stringify(newInteraction)
        }
      );

      setNewInteraction({
        notes: '',
        objection: '',
        next_step: ''
      });

      await load();

      setNotice(
        result.memory_saved
          ? 'Interaction saved to SQLite and retained in Hindsight memory.'
          : 'Interaction saved.'
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function saveOutcome(e) {
    e.preventDefault();
    if (!selected) return;

    setBusy(true);
    setError('');
    setNotice('');

    try {
      const result = await request(
        `/prospects/${selected.id}/outcome`,
        {
          method: 'POST',
          body: JSON.stringify(outcome)
        }
      );

      setNotice(result.message);

      setOutcome({
        outcome: 'won',
        strategy_used: '',
        notes: ''
      });

      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function seedDemo() {
    setBusy(true);
    setError('');
    setNotice('');

    try {
      const r = await request('/demo/seed', {
        method: 'POST'
      });

      setNotice(r.message);
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function crossRecommend(e) {
    e.preventDefault();

    setBusy(true);
    setError('');
    setNotice('');
    setAiResult(null);

    try {
      const r = await request('/intelligence/recommend', {
        method: 'POST',
        body: JSON.stringify({
          extra_context: crossDeal
        })
      });

      setAiTitle('Cross-deal recommendation');
      setAiResult(r);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const navItems = [
    ['overview', 'Overview', Activity],
    ['customers', 'Customers', Users],
    ['intelligence', 'Deal intelligence', BrainCircuit]
  ];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">
            <BrainCircuit size={21} />
          </div>
          <div>
            <strong>DealMind<span> AI</span></strong>
            <small>SALES INTELLIGENCE</small>
          </div>
        </div>

        <div className="workspace-label">WORKSPACE</div>

        <nav>
          {navItems.map(([id, label, Icon]) => (
            <button
              key={id}
              className={`nav-link ${panel === id ? 'active' : ''}`}
              onClick={() => {
                setPanel(id);
                setAiResult(null);
              }}
            >
              <Icon size={17} />
              {label}
              {panel === id && (
                <ChevronRight size={15} className="nav-chevron" />
              )}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="memory-status">
            <div className="status-icon">
              <Database size={17} />
            </div>
            <div>
              <b>Memory system</b>
              <small>
                {health ? 'Hindsight configured' : 'Checking connection'}
              </small>
            </div>
            <span className={`status-dot ${health ? 'online' : ''}`} />
          </div>

          <div className="user-chip">
            <div className="avatar">DM</div>
            <div>
              <b>Demo workspace</b>
              <small>Sales team</small>
            </div>
          </div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb">
            Workspace <span>/</span>
            <b>
              {navItems.find(n => n[0] === panel)?.[1] || 'Overview'}
            </b>
          </div>

          <div className="top-actions">
            <span className="connection">
              <i className={health?.groq_key_configured ? 'green' : ''} />
              {health?.groq_key_configured
                ? 'AI configured'
                : 'API setup needed'}
            </span>

            <button className="icon-btn" onClick={load} title="Refresh">
              <RefreshCw size={17} />
            </button>
          </div>
        </header>

        <div className="page-wrap">
          <div className="page-heading">
            <div>
              <div className="eyebrow">YOUR SALES MEMORY, IN ACTION</div>
              <h1>
                {panel === 'overview'
                  ? 'Good morning, team'
                  : panel === 'customers'
                    ? 'Customer workspace'
                    : 'Cross-deal intelligence'}
              </h1>
              <p>
                {panel === 'overview'
                  ? 'A clear view of your pipeline and the relationships behind every deal.'
                  : panel === 'customers'
                    ? 'Keep every prospect conversation connected and actionable.'
                    : 'Turn previous deal experiences into evidence-backed recommendations.'}
              </p>
            </div>

            <button
              className="primary-btn"
              onClick={() => setShowProspectForm(true)}
            >
              <Plus size={17} /> Add customer
            </button>
          </div>

          {error && (
            <div className="alert error">
              <X size={16} />
              {error}
              <button onClick={() => setError('')}>
                <X size={15} />
              </button>
            </div>
          )}

          {notice && (
            <div className="alert success">
              <Check size={16} />
              {notice}
              <button onClick={() => setNotice('')}>
                <X size={15} />
              </button>
            </div>
          )}

          {panel === 'overview' && (
            <>
              <section className="stats-grid">
                <Stat
                  icon={Users}
                  label="Total prospects"
                  value={prospects.length}
                  note="In your workspace"
                />
                <Stat
                  icon={CircleDollarSign}
                  label="Pipeline value"
                  value={money(totalValue)}
                  note="Across active records"
                />
                <Stat
                  icon={Target}
                  label="Deals won"
                  value={won}
                  note="Recorded outcomes"
                />
                <Stat
                  icon={BrainCircuit}
                  label="Memory enabled"
                  value={health ? 'Ready to test' : 'Offline'}
                  note="Hindsight connection"
                />
              </section>

              <section className="content-grid">
                <div className="card prospects-card">
                  <div className="card-heading">
                    <div>
                      <h2>Active prospects</h2>
                      <p>Recent customer relationships</p>
                    </div>
                    <button
                      className="text-btn"
                      onClick={() => setPanel('customers')}
                    >
                      View all <ArrowUpRight size={14} />
                    </button>
                  </div>

                  <div className="search-box">
                    <Search size={16} />
                    <input
                      placeholder="Search customers or companies"
                      value={query}
                      onChange={e => setQuery(e.target.value)}
                    />
                  </div>

                  <div className="prospect-list">
                    {filtered.length ? (
                      filtered.slice(0, 6).map(p => (
                        <ProspectRow
                          key={p.id}
                          p={p}
                          selected={selected?.id === p.id}
                          onClick={() => setSelectedId(p.id)}
                        />
                      ))
                    ) : (
                      <Empty
                        title="No prospects yet"
                        text="Load sample data or add your first customer."
                      />
                    )}
                  </div>
                </div>

                <div className="card focus-card">
                  <div className="card-heading">
                    <div>
                      <h2>Intelligence workspace</h2>
                      <p>Prepare your next customer conversation</p>
                    </div>
                    <div className="sparkle">
                      <Sparkles size={18} />
                    </div>
                  </div>

                  {selected ? (
                    <>
                      <div className="selected-customer">
                        <div className="large-avatar">
                          {initials(selected.name)}
                        </div>
                        <div>
                          <b>{selected.name}</b>
                          <span>{selected.company}</span>
                        </div>
                        <span className="stage-pill">{selected.stage}</span>
                      </div>

                      <div className="quick-facts">
                        <div>
                          <small>Deal value</small>
                          <b>{money(selected.deal_value)}</b>
                        </div>
                        <div>
                          <small>Interactions</small>
                          <b>{selected.interactions?.length || 0}</b>
                        </div>
                      </div>

                      <div className="action-stack">
                        <button
                          className="action-button"
                          onClick={() => run('prepare', 'AI meeting briefing')}
                          disabled={busy}
                        >
                          <div className="action-icon purple">
                            <BrainCircuit size={17} />
                          </div>
                          <span>
                            <b>Prepare for next call</b>
                            <small>
                              Recall customer history and priorities
                            </small>
                          </span>
                          <ChevronRight size={17} />
                        </button>

                        <button
                          className="action-button"
                          onClick={() =>
                            run('followup', 'Personalized follow-up email')
                          }
                          disabled={busy}
                        >
                          <div className="action-icon blue">
                            <Mail size={17} />
                          </div>
                          <span>
                            <b>Draft follow-up email</b>
                            <small>
                              Use remembered concerns and commitments
                            </small>
                          </span>
                          <ChevronRight size={17} />
                        </button>
                      </div>
                    </>
                  ) : (
                    <Empty
                      title="Select a customer"
                      text="Choose a prospect to see their intelligence workspace."
                    />
                  )}
                </div>
              </section>

              <section className="card bottom-card">
                <div className="card-heading">
                  <div>
                    <h2>Build your first memory</h2>
                    <p>
                      Use sample records to see the complete flow before
                      entering your own data.
                    </p>
                  </div>

                  <button
                    className="secondary-btn"
                    onClick={seedDemo}
                    disabled={busy}
                  >
                    <Sparkles size={16} />
                    {busy ? 'Working…' : 'Load demo data'}
                  </button>
                </div>

                <div className="flow-steps">
                  <FlowStep
                    n="01"
                    title="Add a call note"
                    text="Record a real customer interaction."
                  />
                  <ChevronRight size={17} />
                  <FlowStep
                    n="02"
                    title="Retain in Hindsight"
                    text="The memory system stores key context."
                  />
                  <ChevronRight size={17} />
                  <FlowStep
                    n="03"
                    title="Recall and recommend"
                    text="Generate a briefing backed by memory."
                  />
                </div>
              </section>
            </>
          )}

          {panel === 'customers' && (
            <section className="customers-layout">
              <div className="card customer-list-card">
                <div className="card-heading">
                  <div>
                    <h2>All customers</h2>
                    <p>{prospects.length} prospect records</p>
                  </div>
                  <button
                    className="secondary-btn"
                    onClick={() => setShowProspectForm(true)}
                  >
                    <Plus size={15} /> Add
                  </button>
                </div>

                <div className="search-box">
                  <Search size={16} />
                  <input
                    placeholder="Search customers"
                    value={query}
                    onChange={e => setQuery(e.target.value)}
                  />
                </div>

                {filtered.map(p => (
                  <ProspectRow
                    key={p.id}
                    p={p}
                    selected={selected?.id === p.id}
                    onClick={() => setSelectedId(p.id)}
                  />
                ))}
              </div>

              <div className="card detail-card">
                {selected ? (
                  <>
                    <div className="detail-head">
                      <div className="large-avatar">
                        {initials(selected.name)}
                      </div>
                      <div className="detail-name">
                        <h2>{selected.name}</h2>
                        <p>
                          <Building2 size={14} />
                          {selected.company} · {selected.role}
                        </p>
                      </div>
                      <span className="stage-pill">{selected.stage}</span>
                    </div>

                    <div className="quick-facts">
                      <div>
                        <small>Deal value</small>
                        <b>{money(selected.deal_value)}</b>
                      </div>
                      <div>
                        <small>Interactions</small>
                        <b>{selected.interactions?.length || 0}</b>
                      </div>
                      <div>
                        <small>Email</small>
                        <b className="email-fact">
                          {selected.email || 'Not provided'}
                        </b>
                      </div>
                    </div>

                    <div className="section-title">
                      <h3>Interaction history</h3>
                      <span>
                        {selected.interactions?.length || 0} recorded
                      </span>
                    </div>

                    <div className="timeline">
                      {selected.interactions?.length ? (
                        selected.interactions.map((i, idx) => (
                          <div className="timeline-item" key={i.id}>
                            <div className="timeline-dot" />
                            <div>
                              <small>CALL {idx + 1}</small>
                              <p>{i.notes}</p>

                              {i.objection && (
                                <div className="objection">
                                  <b>Objection:</b> {i.objection}
                                </div>
                              )}

                              {i.next_step && (
                                <div className="next-step">
                                  <b>Next step:</b> {i.next_step}
                                </div>
                              )}
                            </div>
                          </div>
                        ))
                      ) : (
                        <Empty
                          title="No interactions yet"
                          text="Add the first call note below."
                        />
                      )}
                    </div>

                    <form className="inline-form" onSubmit={addInteraction}>
                      <h3>
                        <Plus size={16} /> Add call interaction
                      </h3>

                      <textarea
                        required
                        minLength="5"
                        placeholder="Customer interaction (maximum 150 words)..."
                        value={newInteraction.notes}
                        onChange={e =>
                          setNewInteraction({
                            ...newInteraction,
                            notes: limitWords(e.target.value, 150)
                          })
                        }
                      />
                      <WordCounter value={newInteraction.notes} max={150} />

                      <div className="form-two">
                        <div>
                          <input
                            placeholder="Main objection (maximum 30 words)"
                            value={newInteraction.objection}
                            onChange={e =>
                              setNewInteraction({
                                ...newInteraction,
                                objection: limitWords(e.target.value, 30)
                              })
                            }
                          />
                          <WordCounter value={newInteraction.objection} max={30} />
                        </div>

                        <div>
                          <input
                            placeholder="Next step (maximum 30 words)"
                            value={newInteraction.next_step}
                            onChange={e =>
                              setNewInteraction({
                                ...newInteraction,
                                next_step: limitWords(e.target.value, 30)
                              })
                            }
                          />
                          <WordCounter value={newInteraction.next_step} max={30} />
                        </div>
                      </div>

                      <button className="primary-btn" disabled={busy}>
                        <Database size={15} /> Save interaction + memory
                      </button>
                    </form>

                    <form className="outcome-form" onSubmit={saveOutcome}>
                      <h3>Record deal outcome</h3>

                      <div className="form-two">
                        <select
                          value={outcome.outcome}
                          onChange={e =>
                            setOutcome({
                              ...outcome,
                              outcome: e.target.value
                            })
                          }
                        >
                          <option value="won">Won</option>
                          <option value="lost">Lost</option>
                        </select>

                        <div>
                          <input
                            required
                            placeholder="Strategy used (maximum 50 words)"
                            value={outcome.strategy_used}
                            onChange={e =>
                              setOutcome({
                                ...outcome,
                                strategy_used: limitWords(e.target.value, 50)
                              })
                            }
                          />
                          <WordCounter value={outcome.strategy_used} max={50} />
                        </div>
                      </div>

                      <input
                        placeholder="Outcome notes (maximum 100 words)"
                        value={outcome.notes}
                        onChange={e =>
                          setOutcome({
                            ...outcome,
                            notes: limitWords(e.target.value, 100)
                          })
                        }
                      />
                      <WordCounter value={outcome.notes} max={100} />

                      <button className="secondary-btn" disabled={busy}>
                        Save outcome to memory
                      </button>
                    </form>
                  </>
                ) : (
                  <Empty
                    title="No customer selected"
                    text="Add a customer or load the demo records."
                  />
                )}
              </div>
            </section>
          )}

          {panel === 'intelligence' && (
            <section className="intelligence-layout">
              <div className="card intelligence-intro">
                <div className="eyebrow">SIGNATURE FEATURE</div>
                <h2>Evidence-based deal learning</h2>

                <p>
                  Describe a new prospect's objection. DealMind will search
                  the shared Hindsight memory bank for relevant historical
                  deal experiences, then ask the AI to explain what the
                  evidence supports.
                </p>

                <div className="memory-callout">
                  <BrainCircuit size={19} />
                  <span>
                    <b>Real memory retrieval</b>
                    <small>
                      Recommendations are grounded in recalled deal records,
                      not invented win-rate statistics.
                    </small>
                  </span>
                </div>

                <form onSubmit={crossRecommend}>
                  <label>New prospect situation</label>
                  <textarea
                    value={crossDeal}
                    onChange={e => setCrossDeal(limitWords(e.target.value, 100))}
                    rows={5}
                    placeholder="Describe the new prospect's situation (maximum 100 words)..."
                  />
                  <WordCounter value={crossDeal} max={100} />

                  <button className="primary-btn" disabled={busy}>
                    <Sparkles size={16} />
                    {busy
                      ? 'Searching memory…'
                      : 'Find relevant deal evidence'}
                  </button>
                </form>
              </div>

              <div className="card intelligence-side">
                <div className="card-heading">
                  <div>
                    <h2>How it works</h2>
                    <p>From past experience to a better next step</p>
                  </div>
                </div>

                <div className="learning-list">
                  <FlowStep
                    n="01"
                    title="Capture outcomes"
                    text="Save the objection, strategy used and won/lost result."
                  />
                  <FlowStep
                    n="02"
                    title="Retain cross-deal memory"
                    text="Hindsight keeps reusable experiences in a shared memory bank."
                  />
                  <FlowStep
                    n="03"
                    title="Recall similar situations"
                    text="Retrieve relevant past deals for a new prospect."
                  />
                  <FlowStep
                    n="04"
                    title="Explain the evidence"
                    text="Groq generates a recommendation with caveats."
                  />
                </div>

                <div className="notice-box">
                  <Lightbulb size={17} />
                  <span>
                    Record a few deal outcomes in Customers first. The
                    quality of recommendations depends on the evidence
                    available.
                  </span>
                </div>
              </div>
            </section>
          )}

          {aiResult && (
            <section className="card result-card">
              <div className="card-heading">
                <div>
                  <div className="eyebrow">DEALMIND AI OUTPUT</div>
                  <h2>{aiTitle}</h2>
                  <p>
                    {aiResult.unique_deals_count ?? aiResult.memory_count ?? 0} unique relevant deals
                    {' · '}{aiResult.historical_wins ?? 0} wins
                    {' · '}{aiResult.historical_losses ?? 0} losses
                  </p>
                </div>

                <button
                  className="icon-btn"
                  onClick={() => setAiResult(null)}
                >
                  <X size={17} />
                </button>
              </div>

              <div className="result-text">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {aiResult.answer || ''}
                </ReactMarkdown>
              </div>

              {aiResult.memories_used?.length > 0 && (
                <div className="evidence-list">
                  <h3>
                    <Database size={16} /> Retrieved memory evidence
                  </h3>

                  {aiResult.memories_used.map((m, i) => (
                    <div className="evidence-item" key={i}>
                      <span>{i + 1}</span>
                      {m}
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}

          <footer>
            DealMind AI <span>·</span> Hackathon prototype <span>·</span>
            Local-first development
          </footer>
        </div>
      </main>

      {showProspectForm && (
        <div
          className="modal-backdrop"
          onClick={() => setShowProspectForm(false)}
        >
          <div className="modal" onClick={e => e.stopPropagation()}>
            <div className="modal-head">
              <div>
                <h2>Add a customer</h2>
                <p>
                  Create a prospect profile to start building relationship
                  memory.
                </p>
              </div>

              <button
                className="icon-btn"
                onClick={() => setShowProspectForm(false)}
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={addProspect} className="modal-form">
              <label>
                Customer name
                <input
                  required
                  minLength="2"
                  value={newProspect.name}
                  onChange={e =>
                    setNewProspect({
                      ...newProspect,
                      name: e.target.value
                    })
                  }
                  placeholder="e.g. Priya Sharma"
                />
              </label>

              <label>
                Company
                <input
                  required
                  minLength="2"
                  value={newProspect.company}
                  onChange={e =>
                    setNewProspect({
                      ...newProspect,
                      company: e.target.value
                    })
                  }
                  placeholder="e.g. Northstar Analytics"
                />
              </label>

              <div className="form-two">
                <label>
                  Role
                  <input
                    value={newProspect.role}
                    onChange={e =>
                      setNewProspect({
                        ...newProspect,
                        role: e.target.value
                      })
                    }
                  />
                </label>

                <label>
                  Deal value (INR)
                  <input
                    type="number"
                    min="0"
                    value={newProspect.deal_value}
                    onChange={e =>
                      setNewProspect({
                        ...newProspect,
                        deal_value: e.target.value
                      })
                    }
                  />
                </label>
              </div>

              <label>
                Email (optional)
                <input
                  type="email"
                  value={newProspect.email}
                  onChange={e =>
                    setNewProspect({
                      ...newProspect,
                      email: e.target.value
                    })
                  }
                  placeholder="name@company.com"
                />
              </label>

              <button className="primary-btn" disabled={busy}>
                <Plus size={16} /> Create customer
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

function Stat({ icon: Icon, label, value, note }) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <span>{label}</span>
        <div className="stat-icon">
          <Icon size={17} />
        </div>
      </div>
      <strong>{value}</strong>
      <small>{note}</small>
    </div>
  );
}

function ProspectRow({ p, selected, onClick }) {
  return (
    <button
      className={`prospect-row ${selected ? 'selected' : ''}`}
      onClick={onClick}
    >
      <div className="avatar">{initials(p.name)}</div>
      <div className="prospect-info">
        <b>{p.name}</b>
        <small>{p.company}</small>
      </div>
      <div className="prospect-meta">
        <b>{money(p.deal_value)}</b>
        <small className={p.stage === 'Won' ? 'won' : ''}>{p.stage}</small>
      </div>
      <ChevronRight size={15} />
    </button>
  );
}

function FlowStep({ n, title, text }) {
  return (
    <div className="flow-step">
      <span>{n}</span>
      <div>
        <b>{title}</b>
        <small>{text}</small>
      </div>
    </div>
  );
}

function Empty({ title, text }) {
  return (
    <div className="empty-state">
      <div>
        <FileText size={19} />
      </div>
      <b>{title}</b>
      <p>{text}</p>
    </div>
  );
}

function initials(name = '') {
  return name
    .split(' ')
    .map(s => s[0])
    .slice(0, 2)
    .join('')
    .toUpperCase();
}


export default App;
