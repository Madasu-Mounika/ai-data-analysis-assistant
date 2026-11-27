import { useEffect, useState } from "react";
import axios from "axios";
import Plot from "react-plotly.js";
import "./App.css";

const API_BASE = "http://127.0.0.1:5000/api";

function ResultCard({ item }) {
  const [showCode, setShowCode] = useState(false);

  return (
    <div className="card">
      <h3>Q: {item.question}</h3>
      <div className="explanation">{item.explanation}</div>

      {item.chart && (
        <div style={{ margin: "14px 0" }}>
          <Plot
            data={item.chart.data}
            layout={{
              ...item.chart.layout,
              autosize: true,
              margin: { t: 45, r: 20, l: 45, b: 45 },
            }}
            useResizeHandler={true}
            style={{ width: "100%", height: "380px" }}
          />
        </div>
      )}

      {item.result?.type === "scalar" && (
        <div className="scalar-box">Result: {item.result.data}</div>
      )}

      {item.result?.type === "table" && item.result.data?.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                {Object.keys(item.result.data[0]).map((col) => (
                  <th key={col}>{col}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {item.result.data.map((row, idx) => (
                <tr key={idx}>
                  {Object.values(row).map((val, cIdx) => (
                    <td key={cIdx}>{val === null ? "—" : String(val)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <button className="btn-secondary" onClick={() => setShowCode(!showCode)}>
        {showCode ? "Hide Generated Pandas Code" : "View Generated Pandas Code"}
      </button>

      {showCode && <pre className="code-block">{item.pandas_code}</pre>}
    </div>
  );
}

export default function App() {
  const [datasets, setDatasets] = useState([]);
  const [activeDataset, setActiveDataset] = useState(null);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [reportLoading, setReportLoading] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  const fetchDatasets = async (selectId = null) => {
    const res = await axios.get(`${API_BASE}/datasets`);
    setDatasets(res.data);
    const targetId = selectId || (res.data[0] && res.data[0].id);
    if (targetId) {
      loadDatasetDetails(targetId);
    }
  };

  const loadDatasetDetails = async (id) => {
    const res = await axios.get(`${API_BASE}/datasets/${id}`);
    setActiveDataset(res.data);
    setError("");
  };
  const handleDeleteDataset = async (e, id, filename) => {
    e.stopPropagation(); // Prevents triggering loadDatasetDetails on click
    if (!window.confirm(`Delete "${filename}" and all its analysis history?`)) return;

    try {
      await axios.delete(`${API_BASE}/datasets/${id}`);
      const updatedList = datasets.filter((d) => d.id !== id);
      setDatasets(updatedList);

      if (activeDataset?.id === id) {
        if (updatedList.length > 0) {
          loadDatasetDetails(updatedList[0].id);
        } else {
          setActiveDataset(null);
        }
      }
    } catch (err) {
      setError(err.response?.data?.error || "Failed to delete dataset");
    }
  };
  useEffect(() => {
    fetchDatasets();
  }, []);

  const uploadFile = async (file) => {
    if (!file) return;
    setUploading(true);
    setError("");
    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await axios.post(`${API_BASE}/upload`, formData);
      await fetchDatasets(res.data.dataset_id);
    } catch (err) {
      setError(err.response?.data?.error || "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleUpload = (e) => uploadFile(e.target.files[0]);

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files?.[0]) {
      uploadFile(e.dataTransfer.files[0]);
    }
  };

  const filteredDatasets = datasets.filter((d) =>
    d.filename.toLowerCase().includes(searchTerm.toLowerCase())
  );

  const handleAsk = async (e) => {
    e.preventDefault();
    if (!question.trim() || !activeDataset) return;
    setLoading(true);
    setError("");

    try {
      const res = await axios.post(`${API_BASE}/datasets/${activeDataset.id}/query`, {
        question,
      });
      setActiveDataset((prev) => ({
        ...prev,
        history: [res.data, ...(prev.history || [])],
      }));
      setQuestion("");
    } catch (err) {
      setError(err.response?.data?.error || "Query execution failed");
    } finally {
      setLoading(false);
    }
  };
  const handleAutoReport = async () => {
    if (!activeDataset) return;
    setReportLoading(true);
    setError("");

    try {
      const res = await axios.post(`${API_BASE}/datasets/${activeDataset.id}/auto-report`);
      setActiveDataset((prev) => ({
        ...prev,
        history: [...(res.data.items || []), ...(prev.history || [])],
      }));
    } catch (err) {
      setError(err.response?.data?.error || "Auto-report generation failed");
    } finally {
      setReportLoading(false);
    }
  };

  const profile = activeDataset?.profile;

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand-header">
          <div className="brand-icon">AI</div>
          <h2>
            Data Analyst
            <span>Natural Language BI</span>
          </h2>
        </div>

        <label
          className={`upload-zone ${isDragging ? "dragging" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
        >
          <span style={{ fontSize: "1.4rem" }}>📂</span>
          <span className="upload-title">
            {uploading ? "Profiling dataset..." : "Drop CSV / Excel or Browse"}
          </span>
          <span className="upload-hint">Supports .csv, .xlsx, .xls</span>
          <input
            type="file"
            accept=".csv,.xlsx,.xls"
            onChange={handleUpload}
            disabled={uploading}
          />
        </label>

        <div className="sidebar-section">
          <div className="section-header">
            <span>Saved Datasets</span>
            <span className="count-pill">{datasets.length}</span>
          </div>

          {datasets.length > 2 && (
            <input
              type="text"
              className="search-input"
              placeholder="Filter datasets..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          )}

          <div className="dataset-list">
            {filteredDatasets.length === 0 ? (
              <small style={{ color: "#64748b", padding: "6px 2px" }}>
                {datasets.length === 0 ? "No datasets uploaded yet." : "No matching files."}
              </small>
            ) : (
              filteredDatasets.map((d) => {
                const ext = d.filename.split(".").pop();
                return (
                  <div
                    key={d.id}
                    className={`dataset-item ${activeDataset?.id === d.id ? "active" : ""}`}
                    onClick={() => loadDatasetDetails(d.id)}
                    title={d.filename}
                  >
                    <div className="dataset-top">
                      <span className="dataset-name">{d.filename}</span>
                      <div className="dataset-actions">
                        <span className="ext-badge">{ext}</span>
                        <button
                          type="button"
                          className="delete-btn"
                          title={`Delete ${d.filename}`}
                          onClick={(e) => handleDeleteDataset(e, d.id, d.filename)}
                        >
                          ✕
                        </button>
                      </div>
                    </div>
                    <span className="dataset-meta">
                      {d.row_count.toLocaleString()} rows · {d.col_count} cols
                    </span>
                  </div>
                );
              })
            )}
          </div>
        </div>

        <div className="sidebar-footer">
          <span className="status-dot" />
          <span>AST Sandbox & Gemini Active</span>
        </div>
      </aside>

      <main className="main">
        {!activeDataset ? (
          <div className="card">
            <h3>Welcome to AI Data Analysis Assistant</h3>
            <p style={{ marginTop: "8px", color: "#475569" }}>
              Upload a CSV or Excel file on the left to inspect its schema and ask questions in plain English.
            </p>
          </div>
        ) : (
          <>
            <div className="card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
                <h2>{activeDataset.filename}</h2>
                <button
                  className="btn"
                  onClick={handleAutoReport}
                  disabled={reportLoading || loading}
                  style={{ background: "#0f172a" }}
                >
                  {reportLoading ? "Generating 4-Chart Report..." : "Auto-Generate EDA Report"}
                </button>
              </div>
              <div className="stats-row">
                <span className="badge">{profile.row_count} Rows</span>
                <span className="badge">{profile.column_count} Columns</span>
                {profile.columns.map((c) => (
                  <span key={c.name} className="badge" style={{ background: "#f1f5f9", color: "#334155" }}>
                    {c.name} ({c.dtype})
                  </span>
                ))}
              </div>

              {profile.preview_rows?.length > 0 && (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        {Object.keys(profile.preview_rows[0]).map((col) => (
                          <th key={col}>{col}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {profile.preview_rows.map((row, idx) => (
                        <tr key={idx}>
                          {Object.values(row).map((val, cIdx) => (
                            <td key={cIdx}>{val === null ? "—" : String(val)}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="card">
              <form className="query-form" onSubmit={handleAsk}>
                <input
                  type="text"
                  placeholder="Ask a question (e.g., Compare revenue across all products with a bar chart)"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  disabled={loading}
                />
                <button className="btn" type="submit" disabled={loading}>
                  {loading ? "Analyzing..." : "Analyze"}
                </button>
              </form>
              {error && <div className="error-msg">{error}</div>}
            </div>

            {activeDataset.history?.map((item, idx) => (
              <ResultCard key={item.query_id || item.id || idx} item={item} />
            ))}
          </>
        )}
      </main>
    </div>
  );
}