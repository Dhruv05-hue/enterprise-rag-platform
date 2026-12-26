
import {
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
} from "react";
import { uploadDocument } from "../../services/documents";
import { useToast } from "../../context/ToastContext";

interface UploadDocumentModalProps {
  onClose: () => void;
  onUploadSuccess: () => Promise<void>;
}

const MAX_FILE_SIZE = 10 * 1024 * 1024;

export default function UploadDocumentModal({
  onClose,
  onUploadSuccess,
}: UploadDocumentModalProps) {
  const { showToast } = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);

  const validateFile = (file: File): boolean => {
    const isPdf =
      file.type === "application/pdf" ||
      file.name.toLowerCase().endsWith(".pdf");

    if (!isPdf) {
      showToast(
        "error",
        "Invalid file format",
        "Please select a PDF document."
      );
      return false;
    }

    if (file.size === 0) {
      showToast(
        "error",
        "Empty document",
        "The selected PDF does not contain any data."
      );
      return false;
    }

    if (file.size > MAX_FILE_SIZE) {
      showToast(
        "error",
        "File too large",
        "Your PDF must be smaller than 10 MB."
      );
      return false;
    }

    setSelectedFile(file);
    return true;
  };

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];

    if (file) {
      validateFile(file);
    }

    event.target.value = "";
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);

    if (isUploading) return;

    const file = event.dataTransfer.files?.[0];

    if (file) {
      validateFile(file);
    }
  };

  const handleUpload = async () => {
    if (!selectedFile || isUploading) return;

    setIsUploading(true);
    setUploadProgress(0);

    try {
      const result = await uploadDocument(
        selectedFile,
        setUploadProgress
      );

      // The backend has accepted the upload.
      // Refreshing the list is a separate operation.
      await onUploadSuccess();

      showToast(
        "success",
        "Document uploaded",
        `${result.filename} was uploaded successfully. Ingestion status: ${result.status}.`
      );

      onClose();
    } catch (error: unknown) {
      const axiosError = error as {
        response?: {
          status?: number;
          data?: { detail?: unknown };
        };
      };

      const status = axiosError.response?.status;
      const detail = axiosError.response?.data?.detail;
      const message =
        typeof detail === "string" ? detail : undefined;

      if (status === 409) {
        showToast(
          "warning",
          "Duplicate document",
          message ||
            "This document already exists in your workspace."
        );
      } else if (status === 413) {
        showToast(
          "error",
          "File too large",
          "The uploaded document exceeds the server's size limit."
        );
      } else if (status === 415 || status === 400) {
        showToast(
          "error",
          "Invalid document",
          message || "The backend rejected this PDF document."
        );
      } else {
        showToast(
          "error",
          "Upload failed",
          message || "Unable to upload your document. Please try again."
        );
      }
    } finally {
      setIsUploading(false);
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024 * 1024) {
      return `${(bytes / 1024).toFixed(1)} KB`;
    }

    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#020617]/80 p-4 backdrop-blur-md"
      onMouseDown={(event) => {
        if (
          event.target === event.currentTarget &&
          !isUploading
        ) {
          onClose();
        }
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="upload-modal-title"
        className="w-full max-w-lg overflow-hidden rounded-3xl border border-white/[0.10] bg-[#0F1A30] shadow-[0_25px_100px_rgba(0,0,0,0.65)]"
      >
        {/* Modal header */}
        <div className="flex items-center justify-between border-b border-white/[0.07] px-7 py-6">
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-blue-400/20 bg-gradient-to-br from-blue-500/20 to-cyan-400/10 text-blue-300">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                className="h-6 w-6"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M12 16V4m0 0L7 9m5-5 5 5" />
                <path d="M4 16.5v2A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5v-2" />
              </svg>
            </div>

            <div>
              <h2
                id="upload-modal-title"
                className="text-lg font-semibold tracking-tight text-white"
              >
                Upload document
              </h2>
              <p className="mt-1 text-xs text-slate-400">
                Add knowledge to your workspace
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            disabled={isUploading}
            aria-label="Close upload dialog"
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-white/[0.07] text-xl text-slate-400 transition hover:border-white/15 hover:bg-white/[0.06] hover:text-white disabled:opacity-40"
          >
            ×
          </button>
        </div>

        <div className="space-y-6 p-7">
          {/* Upload drop zone */}
          <div
            onDragEnter={(event) => {
              event.preventDefault();
              if (!isUploading) setIsDragging(true);
            }}
            onDragOver={(event) => event.preventDefault()}
            onDragLeave={(event) => {
              if (
                !event.currentTarget.contains(
                  event.relatedTarget as Node | null
                )
              ) {
                setIsDragging(false);
              }
            }}
            onDrop={handleDrop}
            className={`group relative overflow-hidden rounded-2xl border border-dashed p-8 text-center transition-all duration-300 ${
              isDragging
                ? "border-blue-400 bg-blue-500/[0.10] shadow-[0_0_35px_rgba(59,130,246,0.12)]"
                : "border-slate-600/50 bg-[#080F20]/70 hover:border-blue-400/50 hover:bg-blue-500/[0.035]"
            } ${isUploading ? "pointer-events-none opacity-60" : ""}`}
          >
            {/* Decorative background */}
            <div className="pointer-events-none absolute -right-16 -top-20 h-48 w-48 rounded-full bg-blue-500/[0.06] blur-3xl" />
            <div className="pointer-events-none absolute -bottom-20 -left-16 h-48 w-48 rounded-full bg-cyan-500/[0.04] blur-3xl" />

            <div className="relative flex flex-col items-center">
              {/* Cloud upload icon */}
              <div
                className={`flex h-20 w-20 items-center justify-center rounded-3xl border transition-all duration-300 ${
                  isDragging
                    ? "scale-105 border-blue-300/40 bg-blue-400/15 text-blue-200"
                    : "border-blue-400/20 bg-gradient-to-br from-blue-500/15 to-cyan-400/[0.06] text-blue-300 group-hover:border-blue-400/35 group-hover:shadow-[0_0_30px_rgba(59,130,246,0.12)]"
                }`}
              >
                <svg
                  viewBox="0 0 48 48"
                  fill="none"
                  className="h-10 w-10"
                  stroke="currentColor"
                  strokeWidth="1.7"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="M15 32H12a8 8 0 0 1-.6-16A13 13 0 0 1 36 19a7 7 0 0 1 0 13h-3" />
                  <path d="M24 36V22m0 0-6 6m6-6 6 6" />
                </svg>
              </div>

              <h3 className="mt-6 text-base font-semibold text-white">
                {isDragging
                  ? "Drop your PDF here"
                  : "Drag and drop your PDF"}
              </h3>

              <p className="mt-2 text-sm text-slate-400">
                or browse files from your computer
              </p>

              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                disabled={isUploading}
                className="mt-6 inline-flex items-center gap-2 rounded-xl border border-blue-400/30 bg-gradient-to-r from-blue-600 to-blue-500 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-blue-950/40 transition-all duration-200 hover:-translate-y-0.5 hover:from-blue-500 hover:to-cyan-500 hover:shadow-blue-500/20 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  className="h-4 w-4"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="M12 16V4m0 0L7 9m5-5 5 5" />
                  <path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" />
                </svg>
                Browse files
              </button>

              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,application/pdf"
                onChange={handleFileChange}
                className="hidden"
                disabled={isUploading}
              />

              <div className="mt-7 flex flex-wrap items-center justify-center gap-x-5 gap-y-2 text-xs text-slate-500">
                <span className="flex items-center gap-1.5">
                  <span className="text-blue-400">●</span>
                  PDF documents only
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="text-blue-400">●</span>
                  Maximum 10 MB
                </span>
              </div>
            </div>
          </div>

          {/* Selected file */}
          {selectedFile && (
            <div className="overflow-hidden rounded-2xl border border-blue-400/20 bg-blue-500/[0.045] p-4">
              <div className="flex items-center gap-3">
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border border-rose-400/20 bg-rose-400/10 text-xs font-bold text-rose-300">
                  PDF
                </div>

                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-white">
                    {selectedFile.name}
                  </p>
                  <p className="mt-1 text-xs text-slate-400">
                    {formatFileSize(selectedFile.size)} · PDF document
                  </p>
                </div>

                {!isUploading && (
                  <button
                    type="button"
                    onClick={() => setSelectedFile(null)}
                    aria-label="Remove selected file"
                    className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-lg text-slate-400 transition hover:bg-rose-400/10 hover:text-rose-300"
                  >
                    ×
                  </button>
                )}
              </div>
            </div>
          )}

          {/* Upload progress */}
          {isUploading && (
            <div className="rounded-2xl border border-blue-400/15 bg-blue-500/[0.04] p-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium text-white">
                    Uploading document
                  </p>
                  <p className="mt-1 text-xs text-slate-400">
                    Transferring your PDF securely...
                  </p>
                </div>

                <span className="text-sm font-semibold tabular-nums text-blue-300">
                  {uploadProgress}%
                </span>
              </div>

              <div
                className="mt-4 h-2 overflow-hidden rounded-full bg-white/[0.07]"
                role="progressbar"
                aria-valuenow={uploadProgress}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <div
                  className="h-full rounded-full bg-gradient-to-r from-blue-500 via-blue-400 to-cyan-400 transition-all duration-200"
                  style={{ width: `${uploadProgress}%` }}
                />
              </div>
            </div>
          )}

          {/* Footer actions */}
          <div className="flex flex-col-reverse gap-3 border-t border-white/[0.07] pt-5 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-center text-[11px] text-slate-500 sm:text-left">
              Your documents are stored securely.
            </p>

            <div className="flex gap-3">
              <button
                type="button"
                onClick={onClose}
                disabled={isUploading}
                className="flex-1 rounded-xl border border-white/[0.10] px-5 py-3 text-sm font-medium text-slate-300 transition hover:border-white/20 hover:bg-white/[0.05] hover:text-white disabled:opacity-40 sm:flex-none"
              >
                Cancel
              </button>

              <button
                type="button"
                onClick={handleUpload}
                disabled={!selectedFile || isUploading}
                className="flex flex-1 items-center justify-center gap-2 rounded-xl border border-blue-400/20 bg-gradient-to-r from-blue-600 to-blue-500 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-blue-950/30 transition-all duration-200 hover:-translate-y-0.5 hover:from-blue-500 hover:to-cyan-500 hover:shadow-blue-500/20 disabled:cursor-not-allowed disabled:border-white/[0.06] disabled:bg-slate-700 disabled:text-slate-400 disabled:shadow-none disabled:hover:translate-y-0 sm:flex-none"
              >
                {isUploading ? (
                  <>
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                    Uploading...
                  </>
                ) : (
                  <>
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      className="h-4 w-4"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      aria-hidden="true"
                    >
                      <path d="M12 16V4m0 0L7 9m5-5 5 5" />
                      <path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" />
                    </svg>
                    Upload document
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
