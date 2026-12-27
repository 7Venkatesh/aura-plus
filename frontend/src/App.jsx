
import { useState, useEffect } from "react";
import "./App.css";

const API_URL =
  import.meta.env.VITE_API_URL || (import.meta.env.DEV ? "http://127.0.0.1:8000" : "");
async function api(path, options={}) {
  const token = sessionStorage.getItem("aura-workspace-token") || "";
  const response = await fetch(API_URL + path, {
    ...options,
    headers: {"Content-Type":"application/json", ...(token ? {Authorization:"Bearer " + token} : {}), ...options.headers}
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = typeof data.detail === "string" ? data.detail :
      data.detail?.message || "Request failed (HTTP " + response.status + ").";
    const failure = new Error(message);
    failure.requestId = data.detail?.request_id;
    failure.status = response.status;
    throw failure;
  }
  return data;
}

// ======================================================
// RANDOM EXAMPLE TICKET BANK
// ======================================================

const EXAMPLE_TICKETS = [
  {
    title: "VPN disconnects after password reset",
    description:
      "GlobalProtect VPN connects but disconnects after a few seconds following a corporate password reset. Internal applications are inaccessible. Only one user is affected."
  },
  {
    title: "Active Directory account repeatedly locked",
    description:
      "My AD account keeps getting locked after changing my password. Outlook and Teams on my mobile device may still be using old credentials. I cannot sign in normally."
  },
  {
    title: "Suspicious phishing email received",
    description:
      "An employee received an email impersonating the IT department requesting corporate login credentials. The email contains a suspicious link. The employee has not clicked it."
  },
  {
    title: "Corporate laptop stuck during Windows update",
    description:
      "The laptop has been stuck at 87% during a Windows update for over an hour. The employee cannot access any applications or perform regular work."
  },
  {
    title: "Microsoft Excel crashes on startup",
    description:
      "Excel closes immediately after launching. Other Microsoft Office applications are working normally. The issue started after a recent software update."
  },
  {
    title: "Office network printer not responding",
    description:
      "Print jobs remain queued without printing. Multiple employees cannot print documents using the shared network printer. The printer display shows no obvious errors."
  },
  {
    title: "Outlook unable to send or receive emails",
    description:
      "Outlook displays a disconnected status and cannot send or receive messages. Internet connectivity is working and the employee can access other applications."
  },
  {
    title: "API integration returning authentication errors",
    description:
      "The internal reporting application receives HTTP 401 responses from its integration API after a scheduled credential rotation. Automated reports are failing."
  },
  {
    title: "Entire office experiencing network outage",
    description:
      "Employees across the office cannot access the internet or internal services. Both wired and wireless connections are affected. Business operations have stopped."
  },
  {
    title: "Multi-factor authentication not working",
    description:
      "An employee replaced their mobile phone and can no longer receive Microsoft Authenticator approval requests. Corporate applications are inaccessible."
  },
  {
    title: "Endpoint security malware alert",
    description:
      "Endpoint protection detected a suspicious executable on a corporate workstation. The employee has been instructed not to open the file. Security investigation is required."
  },
  {
    title: "Microsoft Teams microphone not detected",
    description:
      "Teams cannot detect the laptop microphone during meetings. The microphone works in other applications. The employee can join meetings but cannot speak."
  },
  {
    title: "Corporate laptop running extremely slowly",
    description:
      "The laptop takes several minutes to open applications. Task Manager shows sustained high disk utilization. Restarting the laptop did not resolve the issue."
  },
  {
    title: "API requests failing with gateway timeout",
    description:
      "An internal application intermittently receives HTTP 504 gateway timeout errors when requesting data from a backend service. Several employees report delayed operations."
  },
  {
    title: "Unable to access shared network folder",
    description:
      "An employee receives an access denied error when opening a departmental shared folder. Other employees can access the folder normally."
  },
  {
    title: "Application issue with insufficient information",
    description:
      "Something is not working properly on my computer. I am not sure which application is affected and I have not recorded any error messages."
  }
];

// ======================================================
// MAIN APPLICATION
// ======================================================

function App() {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [additionalInfo, setAdditionalInfo] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");
  const [lastExample, setLastExample] = useState(-1);
  const [ticketId, setTicketId] = useState(null);
  const [history, setHistory] = useState([]);
  const [historyError, setHistoryError] = useState("");
  const [actionBusy, setActionBusy] = useState(false);
  const [actualResolution, setActualResolution] = useState("");
  const [actionNote, setActionNote] = useState("");
  const [accessToken,setAccessToken] = useState("");
  const [showAccess,setShowAccess] = useState(false);
  async function refreshHistory() {
    try {
      const d = await api("/api/tickets");
      setHistory(d.tickets || []);
      setHistoryError("");
      setShowAccess(false);
    } catch (e) {
      setHistoryError(e.message);
      if (e.status === 401) setShowAccess(true);
    }
  }
  useEffect(() => { refreshHistory(); }, []);
  async function openTicket(id) {
    setActionBusy(true); setError(""); setActionNote("");
    try {
      const t = await api("/api/tickets/" + encodeURIComponent(id));
      setTitle(t.title || ""); setDescription(t.description || "");
      setTicketId(t.request_id); setAdditionalInfo(""); setFeedback(t.feedback || "");
      setActualResolution(t.actual_resolution || "");
      setResult(t.analysis_result ? {...t.analysis_result, request_id: t.request_id,
        ticket_status: t.status, resolved_at: t.resolved_at, database_saved: true} :
        {request_id:t.request_id,ticket_status:t.status,status:"degraded",database_saved:true,created_at:t.created_at});
      document.getElementById("submission")?.scrollIntoView({behavior:"smooth"});
    } catch(e) { setError(e.message); }
    finally { setActionBusy(false); }
  }
  async function saveTicketFeedback(value) {
    if (!ticketId || actionBusy || loading) return;
    setActionBusy(true); setError(""); setActionNote("");
    try {
      const d = await api("/api/tickets/" + encodeURIComponent(ticketId) + "/feedback",
        {method:"POST",body:JSON.stringify({feedback:value})});
      setFeedback(d.feedback); setActionNote("Feedback saved to the database.");
      await refreshHistory();
    } catch(e) {setError(e.message);}
    finally {setActionBusy(false);}
  }
  async function confirmResolution() {
    if (!ticketId || actionBusy || loading || actualResolution.trim().length < 10) return;
    setActionBusy(true); setError(""); setActionNote("");
    try {
      const d = await api("/api/tickets/" + encodeURIComponent(ticketId) + "/resolve",
        {method:"POST",body:JSON.stringify({actual_resolution:actualResolution.trim()})});
      setResult(prev => ({...prev,ticket_status:d.status,resolved_at:d.resolved_at,database_saved:true}));
      setActionNote("Actual restoration saved; ticket marked resolved.");
      await refreshHistory();
    } catch(e) {setError(e.message);}
    finally {setActionBusy(false);}
  }

  // ====================================================
  // ANALYZE TICKET
  // ====================================================

  async function analyzeTicket(extra = "") {
    if (loading || actionBusy || result?.ticket_status === "resolved") return;

    const fullDescription = extra
      ? `${description}\nAdditional information: ${extra}`
      : description;

    if (title.trim().length < 3) {
      setError("Ticket title must contain at least 3 characters.");
      return;
    }

    if (fullDescription.trim().length < 10) {
      setError("Description must contain at least 10 characters.");
      return;
    }

    if (
      title.trim().length > 300 ||
      fullDescription.trim().length > 10000
    ) {
      setError("Ticket title or description exceeds the allowed length.");
      return;
    }

    setLoading(true);
    setError("");
    setResult(null);
    setFeedback("");

    try {
      const data = await api("/api/analyze", {
        method:"POST", body:JSON.stringify({
          title:title.trim(), description:fullDescription.trim(),
          ...(ticketId ? {request_id:ticketId} : {})
        })
      });
      setTicketId(data.request_id);
      setActualResolution("");
      setActionNote("");
      await refreshHistory();

      setResult(data);
      setDescription(fullDescription);
      setAdditionalInfo("");

    } catch (err) {
      if (err.requestId) setTicketId(err.requestId);
      if (err.status === 401) setShowAccess(true);
      setError(
        `${err.message} Check that the FastAPI backend is running and accessible.`
      );

    } finally {
      setLoading(false);
    }
  }

  // ====================================================
  // RANDOM EXAMPLE GENERATOR
  // ====================================================

  function loadExample() {
    if (loading || actionBusy) return;

    const availableIndexes = EXAMPLE_TICKETS
      .map((_, index) => index)
      .filter(
        (index) =>
          index !== lastExample &&
          EXAMPLE_TICKETS[index].title !== title
      );

    const randomIndex =
      availableIndexes[
        Math.floor(Math.random() * availableIndexes.length)
      ];

    const example = EXAMPLE_TICKETS[randomIndex];

    setTicketId(null); setActualResolution(""); setActionNote("");
    setLastExample(randomIndex);
    setTitle(example.title);
    setDescription(example.description);
    setAdditionalInfo("");
    setResult(null);
    setError("");
    setFeedback("");
  }

  // ====================================================
  // RESET TICKET
  // ====================================================

  function resetTicket() {
    if (loading || actionBusy) return;

    setTicketId(null); setActualResolution(""); setActionNote("");
    setTitle("");
    setDescription("");
    setAdditionalInfo("");
    setResult(null);
    setError("");
    setFeedback("");
  }

  // ====================================================
  // DOWNLOAD ANALYSIS
  // ====================================================

  function downloadResult() {
    if (!result) return;

    const exportData = {
      ...result,
      saved_feedback: feedback || null, actual_resolution: result.ticket_status === "resolved" ? actualResolution : null
    };

    const blob = new Blob(
      [JSON.stringify(exportData, null, 2)],
      { type: "application/json" }
    );

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download =
      `auraplus-${result.request_id || "analysis"}.json`;

    document.body.appendChild(link);
    link.click();
    link.remove();

    URL.revokeObjectURL(url);
  }

  // ====================================================
  // EXTRACT API RESPONSE
  // ====================================================

  const classification = result?.classification;
  const retrieval = result?.retrieval;
  const resolution = result?.resolution;
  const review = result?.review;

  const missingInformation = [
    ...new Set([
      ...(classification?.missing_information || []),
      ...(resolution?.missing_information || [])
    ])
  ];

  // ====================================================
  // USER INTERFACE
  // ====================================================

  return (
    <div className="app">

      {/* SIDEBAR */}

      <aside className="sidebar">
        <div className="brand">
          <div className="logo">A+</div>

          <div>
            <h2>AuraPlus</h2>
            <small>Intelligent IT Service Desk</small>
          </div>
        </div>

        <div className="nav-label">WORKSPACE</div>

        <a className="nav active" href="#submission">
          Ticket Analysis
        </a>

        <a className="nav" href="#classification">
          Classification
        </a>

        <a className="nav" href="#evidence">
          Historical Evidence
        </a>

        <a className="nav" href="#resolution">
          Resolution Assistant
        </a>

        <a className="nav" href="#citations">
          Historical Citations
        </a>

        <a className="nav" href="#interaction">
          User Interaction
        </a>

        <a className="nav" href="#feedback">
          Resolution Feedback
        </a>
        <a className="nav" href="#history">Ticket History</a>

        <div className="sidebar-info">
          <h4>AI Knowledge Base</h4>
          <strong>671</strong>
          <p>Original prepared knowledge-base records</p>
          <p>8 Ticket Categories</p>
          <p>14 Subcategories</p>
          <p>Gemini + Supabase pgvector</p>
        </div>

        <div className="sidebar-footer">
          AuraPlus v2.1
          <br />
          AI-powered analyst assistance
          <br />
          HCLTech AI Hackathon
        </div>
      </aside>

      {/* MAIN CONTENT */}

      <main className="main">

        {/* HEADER */}

        <header className="topbar">
          <div>
            <h2>IT Ticket Analysis</h2>
            <p>Intelligent analysis and resolution</p>
          </div>

          <button
            className="secondary"
            onClick={resetTicket}
            disabled={loading || actionBusy}
          >
            + New Ticket
          </button>
        </header>

        {showAccess && (
          <section className="panel">
            <h2>Private workspace access</h2>
            <p>Enter the workspace token configured on the server. It is kept only for this browser session.</p>
            <form onSubmit={e=>{e.preventDefault();sessionStorage.setItem("aura-workspace-token",accessToken);setAccessToken("");refreshHistory();}}>
              <label htmlFor="workspace-token">Workspace token</label>
              <input id="workspace-token" type="password" autoComplete="off" value={accessToken} onChange={e=>setAccessToken(e.target.value)} required/>
              <button type="submit" className="primary">Unlock</button>
            </form>
          </section>
        )}
        {sessionStorage.getItem("aura-workspace-token") && <button className="secondary" onClick={()=>{
          sessionStorage.removeItem("aura-workspace-token");resetTicket();setHistory([]);refreshHistory();
        }}>Lock workspace</button>}
        {/* HERO SECTION */}

        <section className="hero">
          <span className="eyebrow">
            AI-POWERED IT SUPPORT
          </span>

          <h1>How can we help you?</h1>

          <p>
            Describe your technical issue. AuraPlus
            analyzes the incident, retrieves similar
            historical tickets and recommends
            evidence-based next steps.
          </p>
        </section>

        {/* TICKET SUBMISSION */}

        <section className="panel" id="submission">

          <div className="section-header">
            <h2>Submit an IT ticket</h2>

            <button
              className="secondary"
              onClick={loadExample}
              disabled={loading || actionBusy}
            >
              ↻ Random Example
            </button>
          </div>

          <p className="hint">
            Enter your own IT issue or choose from
            {` ${EXAMPLE_TICKETS.length} `}
            randomized example incidents.
          </p>

          <form
            onSubmit={(event) => {
              event.preventDefault();
              analyzeTicket();
            }}
          >
            <label htmlFor="title">
              Ticket title
            </label>

            <input
              id="title"
              value={title}
              onChange={(e) => {
                setTitle(e.target.value);
                setFeedback("");
                setError("");
              }}
              placeholder="e.g. Unable to connect to VPN"
              minLength={3}
              maxLength={300}
              disabled={loading || actionBusy || result?.ticket_status === "resolved"}
              required
            />

            <label htmlFor="description">
              Describe your issue
            </label>

            <textarea
              id="description"
              value={description}
              onChange={(e) => {
                setDescription(e.target.value);
                setFeedback("");
                setError("");
              }}
              placeholder="Describe the symptoms, error messages, affected applications and business impact."
              rows={6}
              minLength={10}
              maxLength={10000}
              disabled={loading || actionBusy || result?.ticket_status === "resolved"}
              required
            />

            <p className="hint">
              {description.length}/10000 characters
            </p>

            <p className="hint">
              Do not include passwords, API keys,
              recovery keys or personal identifiers.
            </p>

            <button
              className="primary"
              type="submit"
              disabled={loading || actionBusy || result?.ticket_status === "resolved"}
            >
              {loading
                ? "Analyzing ticket..."
                : "Analyze Ticket with AI"}
            </button>
          </form>
        </section>

        {/* LOADING INDICATOR */}

        {loading && (
          <section
            className="panel loading"
            role="status"
            aria-live="polite"
          >
            <div className="spinner"></div>

            <h3>Analyzing your IT issue</h3>

            <p>
              Classifying the incident, generating
              embeddings, searching historical tickets
              and generating recommendations.
            </p>

            <small>
              Please wait while AuraPlus processes
              your request.
            </small>
          </section>
        )}

        {/* ERROR HANDLING */}

        {error && (
          <div className="notice danger" role="alert">
            {error}
          </div>
        )}

        {/* ANALYSIS RESULTS */}

        {result && (
          <>
            <div className="section-header results-header">
              <h2>AI Analysis Results</h2>

              <button
                className="secondary"
                onClick={downloadResult}
              >
                Download JSON
              </button>
            </div>

            {result.status === "degraded" && (
              <div className="notice warning">
                Some AI services could not complete
                processing. Analyst review is required.
              </div>
            )}

            {/* CLASSIFICATION METRICS */}

            <section
              className="metrics"
              id="classification"
            >
              <div className="metric">
                <span>Category</span>

                <h3>
                  {classification?.category || "Unknown"}
                </h3>

                <small>
                  {classification?.subcategory || "Unclassified"}
                </small>
              </div>

              <div className="metric">
                <span>Priority</span>

                <h3
                  className={
                    classification?.priority?.toLowerCase()
                  }
                >
                  {classification?.priority || "Unassigned"}
                </h3>

                <small>Incident severity</small>
              </div>

              <div className="metric">
                <span>Model Confidence</span>

                <h3>
                  {classification?.confidence != null
                    ? `${(
                        classification.confidence * 100
                      ).toFixed(1)}%`
                    : "Unavailable"}
                </h3>

                <small>Self-reported estimate</small>
              </div>

              <div className="metric">
                <span>Historical Matches</span>

                <h3>
                  {retrieval?.retrieved_count ?? 0}
                </h3>

                <small>
                  {retrieval?.candidate_count ?? 0}
                  {" "}candidate sources
                </small>
              </div>
            </section>

            {/* CLASSIFICATION REASONING */}

            <section className="panel">
              <h2>Classification Reasoning</h2>

              <p>
                {classification?.reason ||
                  "Classification reasoning unavailable."}
              </p>

              <p className="hint">
                Model:{" "}
                {classification?.model_used || "Unavailable"}
              </p>

              <p className="hint">
                Status:{" "}
                {classification?.classification_status ||
                  "Unknown"}
              </p>
            </section>

            {/* RESOLUTION */}

            <section className="panel" id="resolution">

              <div className="section-header">
                <h2>Recommended Resolution</h2>

                <span
                  className={`tag ${
                    resolution?.resolution_mode === "grounded"
                      ? "green"
                      : "amber"
                  }`}
                >
                  {resolution?.resolution_mode
                    ?.replaceAll("_", " ") || "Unavailable"}
                </span>
              </div>

              {resolution?.resolution_mode === "grounded" && (
                <div className="notice">
                  This recommendation is supported by
                  selected historical evidence.
                  Analyst approval is still required.
                </div>
              )}

              {resolution?.resolution_mode === "tentative" && (
                <div className="notice warning">
                  Insufficient historical evidence.
                  The following guidance is tentative
                  and has not been historically verified.
                </div>
              )}

              {resolution?.resolution_mode ===
                "clarification_required" && (
                <div className="notice warning">
                  Additional information is required
                  before a reliable resolution can be
                  recommended.
                </div>
              )}

              {review?.mandatory_human_review && (
                <div className="notice warning">
                  Mandatory human review required.
                </div>
              )}

              {resolution?.evidence_conflict && (
                <div className="notice warning">
                  Conflicting historical evidence detected.
                  Analyst investigation is required.
                </div>
              )}

              <h4>Issue Summary</h4>

              <p>
                {resolution?.issue_summary ||
                  "Issue summary unavailable."}
              </p>

              <h4>Possible Root Cause</h4>

              <p>
                {resolution?.possible_root_cause ||
                  "Root cause has not been established."}
              </p>

              <h4>Troubleshooting Steps</h4>

              {resolution?.resolution_steps?.length ? (
                resolution.resolution_steps.map((step, i) => (
                  <div className="step" key={i}>

                    <div className="step-number">
                      {i + 1}
                    </div>

                    <div>
                      <strong>{step.action}</strong>

                      <p>
                        Expected result:{" "}
                        {step.expected_result}
                      </p>

                      {!!step.source_ticket_ids?.length && (
                        <small className="source">
                          Sources:{" "}
                          {step.source_ticket_ids.join(", ")}
                        </small>
                      )}
                    </div>
                  </div>
                ))
              ) : (
                <p className="hint">
                  No troubleshooting steps available.
                  Additional investigation may be required.
                </p>
              )}

              {resolution?.escalation_reason && (
                <div className="notice warning">
                  <strong>Escalation Reason</strong>

                  <p>
                    {resolution.escalation_reason}
                  </p>
                </div>
              )}

              <p className="hint">
                Resolution confidence:{" "}
                {resolution?.confidence != null
                  ? `${(
                      resolution.confidence * 100
                    ).toFixed(1)}% (self-reported)`
                  : "Unavailable"}
              </p>

              <p className="hint">
                Resolution model:{" "}
                {resolution?.model_used || "Unavailable"}
              </p>

              <p className="hint">
                All recommendations require analyst approval.
                AuraPlus does not execute remediation.
              </p>
            </section>

            {/* HISTORICAL RETRIEVAL */}

            <section className="panel" id="evidence">

              <div className="section-header">
                <h2>Similar Historical Tickets</h2>

                <span className="tag">
                  Threshold:{" "}
                  {retrieval?.similarity_threshold ?? 0.85}
                </span>
              </div>

              <p className="hint">
                Tickets are ranked using semantic
                cosine similarity.
              </p>

              {!retrieval?.historical_matches?.length && (
                <p>No historical matches available.</p>
              )}

              {retrieval?.historical_matches?.map(
                (match, i) => (
                  <div className="match" key={i}>

                    <div className="section-header">
                      <strong>
                        #{match.rank} {match.title}
                      </strong>

                      <strong>
                        {Number(match.similarity).toFixed(4)}
                      </strong>
                    </div>

                    <p className="hint">
                      Ticket ID: {match.source_ticket_id}
                    </p>

                    <p className="hint">
                      {match.category} · {match.subcategory}
                      {match.priority
                        ? ` · ${match.priority}`
                        : ""}
                    </p>

                    <div className="progress">
                      <div
                        className={
                          match.passes_similarity_threshold
                            ? "fill pass"
                            : "fill fail"
                        }
                        style={{
                          width: `${Math.max(
                            0,
                            Math.min(
                              100,
                              Number(match.similarity) * 100
                            )
                          )}%`
                        }}
                      />
                    </div>

                    <span
                      className={`tag ${
                        match.passes_similarity_threshold
                          ? "green"
                          : "amber"
                      }`}
                    >
                      {match.used_in_resolution
                        ? "Cited in resolution"
                        : match.candidate_evidence
                        ? "Candidate evidence"
                        : match.passes_similarity_threshold
                        ? "Threshold passed; not selected"
                        : "Below similarity threshold"}
                    </span>
                  </div>
                )
              )}
            </section>

            {/* CITATIONS */}

            <section className="panel" id="citations">
              <h2>Historical Citations</h2>

              {resolution?.citations?.length ? (
                resolution.citations.map((citation, i) => (
                  <div className="citation" key={i}>

                    <strong>
                      Source: {citation.source_ticket_id}
                    </strong>

                    <blockquote>
                      {citation.excerpt}
                    </blockquote>

                    <p>
                      <strong>Supporting Reason: </strong>
                      {citation.supporting_reason}
                    </p>
                  </div>
                ))
              ) : (
                <p className="hint">
                  No historical citations were used.
                  This response is not historically grounded.
                </p>
              )}
            </section>

            {/* HUMAN REVIEW */}

            <section className="panel">
              <h2>Review and Safety Status</h2>

              <p>
                <strong>Mandatory human review: </strong>
                {review?.mandatory_human_review === true
                  ? "Required"
                  : review?.mandatory_human_review === false
                  ? "No additional mandatory escalation"
                  : "Unknown"}
              </p>

              <p>
                <strong>Analyst approval: </strong>
                {review?.analyst_approval_required === true
                  ? "Required"
                  : "Not confirmed"}
              </p>

              <p>
                <strong>Review status: </strong>
                {review?.review_status || "Unknown"}
              </p>

              <p>
                <strong>Automatic remediation: </strong>
                {review?.automatic_remediation === false
                  ? "Disabled"
                  : "Not confirmed"}
              </p>

              <p>
                <strong>Resolution verified: </strong>
                {resolution?.guidance_verified === true
                  ? "Yes"
                  : "Not verified"}
              </p>
            </section>

            {/* USER INTERACTION */}

            <section className="panel" id="interaction">
              <h2>Continue the Conversation</h2>

              <p>
                Provide additional information to improve
                the analysis of your ticket.
              </p>

              {missingInformation.length > 0 && (
                <div className="notice">

                  <strong>
                    Information requested:
                  </strong>

                  <ul>
                    {missingInformation.map((item, i) => (
                      <li key={i}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}

              <label htmlFor="additional-info">
                Additional Information
              </label>

              <textarea
                id="additional-info"
                rows={4}
                value={additionalInfo}
                onChange={(e) =>
                  setAdditionalInfo(e.target.value)
                }
                maxLength={10000}
                placeholder="Provide additional symptoms, error messages or clarification..."
                disabled={loading}
              />

              <p className="hint">
                Do not provide passwords, credentials
                or sensitive personal information.
              </p>

              <button
                className="primary"
                disabled={!additionalInfo.trim() || loading || actionBusy || result.ticket_status === "resolved"}
                onClick={() =>
                  analyzeTicket(additionalInfo.trim())
                }
              >
                Update Analysis
              </button>
            </section>

            {/* FEEDBACK */}

            <section className="panel" id="feedback">
              <h2>Resolution Feedback</h2>

              <p>
                Was this recommendation useful?
              </p>

              <div className="feedback-buttons">

                {["Helpful", "Incorrect", "Unresolved"].map(
                  (item) => (
                    <button
                      key={item}
                      className={
                        feedback === item
                          ? "primary"
                          : "secondary"
                      }
                      aria-pressed={feedback === item}
                      disabled={actionBusy || loading}
                      onClick={() => saveTicketFeedback(item)}
                    >
                      {item}
                    </button>
                  )
                )}

              </div>

              {feedback && (
                <div className="notice">
                  Feedback saved: {feedback}.
                </div>
              )}
            </section>

            <section className="panel" id="confirm-resolution">
              <h2>Confirm actual resolution</h2>
              <p>Status: <strong>{result.ticket_status || "Unknown"}</strong></p>
              <p className="hint">An analyst must confirm service restoration. AI suggestions never close a ticket automatically.</p>
              <label htmlFor="actual-resolution">What was actually done?</label>
              <textarea id="actual-resolution" value={actualResolution} onChange={e=>setActualResolution(e.target.value)}
                maxLength={10000} rows={4} disabled={actionBusy || loading || result.ticket_status==="resolved"}/>
              <button className="primary" disabled={actionBusy || loading || actualResolution.trim().length<10 ||
                !["awaiting_review","in_progress","clarification_required"].includes(result.ticket_status)}
                onClick={confirmResolution}>Confirm restored service</button>
              {actionNote && <div className="notice" role="status">{actionNote}</div>}
              {result.resolved_at && <p className="hint">Resolved: {new Date(result.resolved_at).toLocaleString()}</p>}
            </section>
            {/* PROCESSING INFORMATION */}

            <section className="panel">
              <h2>Analysis Information</h2>

              <p>
                <strong>Request ID: </strong>
                {result.request_id || "Unavailable"}
              </p>

              <p>
                <strong>Processing Time: </strong>
                {result.processing_time_seconds != null
                  ? `${Number(
                      result.processing_time_seconds
                    ).toFixed(2)} seconds`
                  : "Unavailable"}
              </p>

              <p>
                <strong>Created At: </strong>
                {result.created_at
                  ? new Date(result.created_at).toLocaleString()
                  : "Unavailable"}
              </p>

              <p>
                <strong>Recommendation Generated At: </strong>
                {result.recommended_at
                  ? new Date(result.recommended_at).toLocaleString()
                  : "Unavailable"}
              </p>

              <p>
                <strong>Analysis Status: </strong>
                {result.status || "Unknown"}
              </p>

              <p className="hint">
                Processing time represents recommendation
                latency, not actual ticket resolution time.
              </p>
            </section>

            <footer className="result-footer">
              AuraPlus — Intelligent IT Ticket Analysis
              and Resolution
              <br />
              HCLTech AI Hackathon
            </footer>
          </>
        )}
        <section className="panel" id="history">
          <div className="section-header"><h2>Ticket history</h2><button className="secondary" disabled={actionBusy || loading} onClick={refreshHistory}>Refresh</button></div>
          {historyError && <p className="hint" role="alert">{historyError}</p>}
          {!historyError && !history.length && <p className="hint">No saved tickets yet.</p>}
          <div className="history-list">{history.map(t=><button key={t.request_id} className="history-row" disabled={actionBusy || loading} onClick={()=>openTicket(t.request_id)}>
            <strong>{t.title}</strong><span>{t.status?.replaceAll("_"," ")} · {t.priority || "Pending"}</span>
            <small>{t.created_at ? new Date(t.created_at).toLocaleString() : ""}</small>
          </button>)}</div>
        </section>
      </main>
    </div>
  );
}

export default App;
