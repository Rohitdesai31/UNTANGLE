
import React, { useRef, useState } from "react";

import {
  createJob,
  uploadJobFiles,
  processJobAsync,
} from "../services/api";

import "../styles/upload-panel.css";

export default function UploadPanel({ onProcessingStart }) {
  const [pidFile, setPidFile] = useState(null);
  const [ioFile, setIoFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [dragging, setDragging] = useState(null);

  const pidInputRef = useRef(null);
  const ioInputRef = useRef(null);

  function formatFileSize(bytes) {
    if (!bytes) {
      return "0 KB";
    }

    if (bytes < 1024 * 1024) {
      return `${(bytes / 1024).toFixed(1)} KB`;
    }

    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function selectPidFile(file) {
    if (!file) {
      return;
    }

    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Please select a valid P&ID PDF file.");
      return;
    }

    setError("");
    setPidFile(file);
  }

  function selectIoFile(file) {
    if (!file) {
      return;
    }

    const name = file.name.toLowerCase();

    if (!name.endsWith(".xlsx") && !name.endsWith(".xls")) {
      setError("Please select a valid IO List Excel file.");
      return;
    }

    setError("");
    setIoFile(file);
  }

  function handleDrop(type, event) {
    event.preventDefault();
    setDragging(null);

    if (loading) {
      return;
    }

    const file = event.dataTransfer.files?.[0];

    if (type === "pid") {
      selectPidFile(file);
    } else {
      selectIoFile(file);
    }
  }

  function handleDragOver(type, event) {
    event.preventDefault();

    if (!loading) {
      setDragging(type);
    }
  }

  function handleDragLeave(event) {
    if (!event.currentTarget.contains(event.relatedTarget)) {
      setDragging(null);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();

    if (!pidFile || !ioFile) {
      setError(
        "Please select both the P&ID PDF and IO List Excel file."
      );
      return;
    }

    try {
      setLoading(true);
      setError("");

      const job = await createJob();

      await uploadJobFiles(
        job.id,
        pidFile,
        ioFile
      );

      await processJobAsync(job.id);

      if (onProcessingStart) {
        onProcessingStart(job.id);
      }

    } catch (err) {
      setLoading(false);

      setError(
        err instanceof Error
          ? err.message
          : "Unable to start UNTANGLE processing."
      );
    }
  }

  return (
    <div className="ut-upload-card">
      <div className="ut-upload-header">
        <div>
          <div className="ut-upload-eyebrow">
            INPUT DOCUMENTS
          </div>

          <h2 className="ut-upload-title">
            Upload your engineering files
          </h2>

          <p className="ut-upload-description">
            Provide the customer P&ID and its corresponding IO List.
            UNTANGLE will analyze, simplify, and validate the process.
          </p>
        </div>

        <div className="ut-upload-status">
          <span className="ut-upload-status-dot" />
          READY
        </div>
      </div>

      <form onSubmit={handleSubmit}>
        <div className="ut-upload-grid">

          <div
            className={`ut-file-zone ${
              dragging === "pid"
                ? "ut-file-zone-dragging"
                : ""
            } ${
              pidFile
                ? "ut-file-zone-selected"
                : ""
            }`}
            onDragOver={(event) =>
              handleDragOver("pid", event)
            }
            onDragLeave={handleDragLeave}
            onDrop={(event) =>
              handleDrop("pid", event)
            }
            onClick={() => {
              if (!loading) {
                pidInputRef.current?.click();
              }
            }}
          >
            <input
              ref={pidInputRef}
              type="file"
              accept=".pdf"
              disabled={loading}
              className="ut-hidden-file-input"
              onChange={(event) => {
                selectPidFile(
                  event.target.files?.[0]
                );
              }}
            />

            <div className="ut-file-icon ut-file-icon-pdf">
              PDF
            </div>

            <div className="ut-file-content">
              <div className="ut-file-type">
                P&ID PDF
              </div>

              {pidFile ? (
                <>
                  <div className="ut-file-name">
                    {pidFile.name}
                  </div>

                  <div className="ut-file-meta">
                    <span className="ut-file-check">✓</span>
                    {formatFileSize(pidFile.size)}
                    <span>•</span>
                    Ready
                  </div>
                </>
              ) : (
                <>
                  <div className="ut-file-action">
                    Drop your P&ID here
                  </div>

                  <div className="ut-file-meta">
                    or click to browse · PDF only
                  </div>
                </>
              )}
            </div>

            <div className="ut-file-arrow">
              →
            </div>
          </div>

          <div
            className={`ut-file-zone ${
              dragging === "io"
                ? "ut-file-zone-dragging"
                : ""
            } ${
              ioFile
                ? "ut-file-zone-selected"
                : ""
            }`}
            onDragOver={(event) =>
              handleDragOver("io", event)
            }
            onDragLeave={handleDragLeave}
            onDrop={(event) =>
              handleDrop("io", event)
            }
            onClick={() => {
              if (!loading) {
                ioInputRef.current?.click();
              }
            }}
          >
            <input
              ref={ioInputRef}
              type="file"
              accept=".xlsx,.xls"
              disabled={loading}
              className="ut-hidden-file-input"
              onChange={(event) => {
                selectIoFile(
                  event.target.files?.[0]
                );
              }}
            />

            <div className="ut-file-icon ut-file-icon-excel">
              XLS
            </div>

            <div className="ut-file-content">
              <div className="ut-file-type">
                IO LIST EXCEL
              </div>

              {ioFile ? (
                <>
                  <div className="ut-file-name">
                    {ioFile.name}
                  </div>

                  <div className="ut-file-meta">
                    <span className="ut-file-check">✓</span>
                    {formatFileSize(ioFile.size)}
                    <span>•</span>
                    Ready
                  </div>
                </>
              ) : (
                <>
                  <div className="ut-file-action">
                    Drop your IO List here
                  </div>

                  <div className="ut-file-meta">
                    or click to browse · XLSX / XLS
                  </div>
                </>
              )}
            </div>

            <div className="ut-file-arrow">
              →
            </div>
          </div>

        </div>

        {error && (
          <div className="ut-upload-error">
            <span>!</span>
            {error}
          </div>
        )}

        <div className="ut-upload-footer">
          <div className="ut-upload-security">
            <span className="ut-security-icon">✓</span>

            <div>
              <strong>Engineering data workflow</strong>
              <span>
                Files are processed through the UNTANGLE pipeline.
              </span>
            </div>
          </div>

          <button
            type="submit"
            className="ut-start-button"
            disabled={loading}
          >
            <span>
              {loading
                ? "Uploading & Starting..."
                : "Upload & Start Analysis"}
            </span>

            {!loading && (
              <span className="ut-start-arrow">
                →
              </span>
            )}

            {loading && (
              <span className="ut-button-spinner" />
            )}
          </button>
        </div>
      </form>
    </div>
  );
}

