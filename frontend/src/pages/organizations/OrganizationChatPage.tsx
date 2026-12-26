
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useParams } from "react-router-dom";

import {
  getOrganizationDocuments,
  type OrganizationDocumentItem,
} from "../../services/organizationDocuments";

import { downloadDocument } from "../../services/documents";

import {
  queryRAG,
  type RAGCitation,
} from "../../services/rag";

import { validateAndDeduplicateCitations } from "../../utils/citationUtils";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: RAGCitation[];
  sourceFilename?: string;
  insufficientContext?: boolean;
  error?: boolean;
}

function getApiError(error: unknown): string {
  const apiError = error as {
    response?: {
      data?: {
        detail?: string;
      };
    };
    message?: string;
  };

  return (
    apiError.response?.data?.detail ||
    apiError.message ||
    "Something went wrong. Please try again."
  );
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDate(value: string): string {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "Unknown date";

  return date.toLocaleDateString();
}

export default function OrganizationChatPage() {
  const { organizationId } = useParams<{
    organizationId: string;
  }>();

  const parsedOrganizationId = Number(organizationId);

  const [documents, setDocuments] = useState<
    OrganizationDocumentItem[]
  >([]);

  const [selectedDocumentId, setSelectedDocumentId] = useState("");

  const [messages, setMessages] = useState<ChatMessage[]>([]);

  const [question, setQuestion] = useState("");

  const [loadingDocuments, setLoadingDocuments] = useState(true);
  const [sending, setSending] = useState(false);
  const [documentError, setDocumentError] = useState("");
  const [openingCitation, setOpeningCitation] = useState<string | null>(
    null
  );

  const activePopupRef = useRef<Window | null>(null);
  const objectUrlsRef = useRef<Set<string>>(new Set());

  const processedDocuments = useMemo(
    () => documents.filter((document) => document.status === "processed"),
    [documents]
  );

  const selectedDocument = useMemo(
    () =>
      documents.find(
        (document) => String(document.id) === selectedDocumentId
      ) ?? null,
    [documents, selectedDocumentId]
  );

  const loadDocuments = useCallback(async () => {
    if (
      !Number.isInteger(parsedOrganizationId) ||
      parsedOrganizationId <= 0
    ) {
      setDocumentError("Invalid organization ID.");
      setLoadingDocuments(false);
      return;
    }

    try {
      setLoadingDocuments(true);
      setDocumentError("");

      const response = await getOrganizationDocuments(
        parsedOrganizationId
      );

      setDocuments(response.documents);
    } catch (error) {
      setDocumentError(getApiError(error));
    } finally {
      setLoadingDocuments(false);
    }
  }, [parsedOrganizationId]);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments]);

  // Release temporary PDF resources when the chat page unmounts.
  useEffect(() => {
    return () => {
      activePopupRef.current?.close();

      objectUrlsRef.current.forEach((url) => {
        URL.revokeObjectURL(url);
      });

      objectUrlsRef.current.clear();
    };
  }, []);

  const handleDocumentChange = (documentId: string) => {
    if (sending) return;

    setSelectedDocumentId(documentId);
    setMessages([]);
    setQuestion("");
  };

  const handleOpenCitation = async (
    citation: RAGCitation,
    messageId: string
  ) => {
    if (
      !selectedDocument ||
      citation.document_id !== selectedDocument.id ||
      !Number.isInteger(citation.page_number) ||
      citation.page_number === null ||
      citation.page_number <= 0 ||
      openingCitation !== null
    ) {
      return;
    }

    const popup = window.open("", "_blank");

    if (!popup) {
      setDocumentError(
        "Your browser blocked the PDF window. Allow pop-ups and try again."
      );
      return;
    }

    activePopupRef.current = popup;
    setOpeningCitation(`${messageId}:${citation.chunk_id}`);

    try {
      popup.document.title = "Opening document...";
      popup.document.body.innerHTML =
        "<p style='font-family: sans-serif; padding: 24px;'>Loading authorized PDF...</p>";

      const pdfBlob = await downloadDocument(citation.document_id);

      if (pdfBlob.type && !pdfBlob.type.includes("pdf")) {
        throw new Error("The server did not return a PDF document.");
      }

      const objectUrl = URL.createObjectURL(pdfBlob);
      objectUrlsRef.current.add(objectUrl);

      popup.location.href = `${objectUrl}#page=${citation.page_number}`;

      // Keep the object URL available while the PDF is open.
      // It is revoked when the chat page is unmounted.
    } catch (error) {
      popup.close();
      activePopupRef.current = null;
      setDocumentError(getApiError(error));
    } finally {
      setOpeningCitation(null);
    }
  };

  const handleSendMessage = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();

    const trimmedQuestion = question.trim();

    if (
      !trimmedQuestion ||
      !selectedDocument ||
      sending ||
      trimmedQuestion.length > 2000
    ) {
      return;
    }

    const documentId = selectedDocument.id;
    const documentFilename = selectedDocument.filename;

    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: trimmedQuestion,
    };

    setMessages((previous) => [...previous, userMessage]);
    setQuestion("");
    setSending(true);
    setDocumentError("");

    try {
      const response = await queryRAG({
        question: trimmedQuestion,
        document_id: documentId,
      });

      const validCitations = validateAndDeduplicateCitations(
        response.citations,
        documentId
      );

      const assistantMessage: ChatMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: response.answer,
        citations: validCitations,
        sourceFilename: documentFilename,
        insufficientContext: response.insufficient_context,
      };

      setMessages((previous) => [...previous, assistantMessage]);
    } catch (error) {
      const errorMessage: ChatMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: getApiError(error),
        error: true,
      };

      setMessages((previous) => [...previous, errorMessage]);
    } finally {
      setSending(false);
    }
  };

  const handleNewChat = () => {
    if (sending) return;

    setMessages([]);
    setQuestion("");
    setDocumentError("");
  };

  return (
    <section className="flex min-h-[650px] flex-col overflow-hidden rounded-2xl border border-slate-800 bg-slate-950">

      {/* Chat header */}
      <header className="flex flex-col justify-between gap-4 border-b border-slate-800 p-5 sm:flex-row sm:items-center">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-blue-500/20 bg-blue-500/10 text-xl text-blue-400">
            ✧
          </div>

          <div>
            <h2 className="text-lg font-bold text-white">
              Northstar AI
            </h2>

            <p className="text-xs text-slate-400">
              Ask questions about your organization documents
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={handleNewChat}
          disabled={sending || messages.length === 0}
          className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-700 px-4 py-2 text-sm font-medium text-slate-300 transition hover:border-blue-500/40 hover:bg-blue-500/10 hover:text-white disabled:cursor-not-allowed disabled:opacity-40"
        >
          <span aria-hidden="true">＋</span>
          New chat
        </button>
      </header>

      {/* Document selector */}
      <div className="border-b border-slate-800 bg-slate-900/40 p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="min-w-0 flex-1">
            <label
              htmlFor="chat-document"
              className="mb-2 block text-xs font-semibold uppercase tracking-wider text-slate-400"
            >
              Knowledge source
            </label>

            <select
              id="chat-document"
              value={selectedDocumentId}
              onChange={(event) =>
                handleDocumentChange(event.target.value)
              }
              disabled={loadingDocuments || sending}
              className="w-full rounded-xl border border-slate-700 bg-slate-900 px-4 py-3 text-sm text-white outline-none transition focus:border-blue-500 disabled:opacity-60"
            >
              <option value="">
                Select a processed document
              </option>

              {documents.map((document) => (
                <option
                  key={document.id}
                  value={String(document.id)}
                  disabled={document.status !== "processed"}
                >
                  {document.filename}
                  {document.status !== "processed"
                    ? ` (${document.status})`
                    : ""}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={() => void loadDocuments()}
            disabled={loadingDocuments || sending}
            className="rounded-xl border border-slate-700 px-4 py-3 text-sm font-medium text-slate-300 transition hover:bg-slate-800 hover:text-white disabled:opacity-50"
          >
            {loadingDocuments ? "Loading..." : "↻ Refresh"}
          </button>
        </div>

        {selectedDocument && (
          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-slate-400">
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              Processed document
            </span>

            <span>ID: {selectedDocument.id}</span>

            <span>{formatFileSize(selectedDocument.file_size)}</span>

            <span>
              Uploaded {formatDate(selectedDocument.created_at)}
            </span>
          </div>
        )}
      </div>

      {/* Conversation area */}
      <div className="flex flex-1 flex-col gap-5 overflow-y-auto p-5">
        {messages.length === 0 && (
          <div className="flex flex-1 flex-col items-center justify-center py-12 text-center">
            <div className="mb-5 flex h-16 w-16 items-center justify-center rounded-2xl border border-blue-500/20 bg-blue-500/10 text-3xl text-blue-400">
              ✧
            </div>

            <h3 className="text-xl font-bold text-white">
              Ask your documents anything
            </h3>

            <p className="mt-3 max-w-md text-sm leading-relaxed text-slate-400">
              Select a processed organization document above and ask
              questions. Northstar AI will retrieve relevant information
              and provide answers with page citations.
            </p>

            {!selectedDocument && (
              <p className="mt-5 text-xs text-slate-500">
                Select a knowledge source to get started.
              </p>
            )}
          </div>
        )}

        {messages.map((message) => (
          <div
            key={message.id}
            className={`flex ${
              message.role === "user"
                ? "justify-end"
                : "justify-start"
            }`}
          >
            <div
              className={`max-w-[90%] rounded-2xl p-4 sm:max-w-[80%] ${
                message.role === "user"
                  ? "rounded-br-md border border-blue-500/20 bg-blue-500/10 text-blue-50"
                  : message.error
                    ? "rounded-bl-md border border-red-500/20 bg-red-500/5 text-red-300"
                    : "rounded-bl-md border border-slate-800 bg-slate-900 text-slate-200"
              }`}
            >
              <p className="mb-2 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                {message.role === "user" ? "You" : "Northstar AI"}
              </p>

              <p className="whitespace-pre-wrap text-sm leading-7">
                {message.content}
              </p>

              {message.insufficientContext && (
                <p className="mt-3 border-t border-slate-700 pt-3 text-xs text-amber-300">
                  Insufficient document context. Try asking a more
                  specific question or selecting another document.
                </p>
              )}

              {message.citations && message.citations.length > 0 && (
                <div className="mt-4 border-t border-slate-700 pt-3">
                  <p className="mb-2 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    Verified sources
                  </p>

                  <p className="mb-3 truncate text-xs text-slate-500">
                    {message.sourceFilename}
                  </p>

                  <div className="flex flex-wrap gap-2">
                    {message.citations.map((citation) => {
                      const citationKey =
                        `${message.id}:${citation.chunk_id}`;

                      const canOpen =
                        citation.page_number !== null &&
                        citation.page_number > 0;

                      return (
                        <button
                          key={`${citation.document_id}-${citation.chunk_id}-${citation.page_number}`}
                          type="button"
                          disabled={
                            !canOpen ||
                            openingCitation !== null
                          }
                          onClick={() =>
                            void handleOpenCitation(
                              citation,
                              message.id
                            )
                          }
                          title={
                            canOpen
                              ? `Open ${message.sourceFilename}, page ${citation.page_number}`
                              : "Page number unavailable"
                          }
                          className="inline-flex items-center gap-2 rounded-lg border border-blue-500/20 bg-blue-500/5 px-3 py-2 text-xs text-blue-300 transition hover:border-blue-400/50 hover:bg-blue-500/15 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          <span aria-hidden="true">↗</span>

                          {citation.page_number !== null
                            ? `Page ${citation.page_number}`
                            : "Page unavailable"}

                          <span className="text-slate-500">
                            · Chunk {citation.chunk_id}
                          </span>

                          {openingCitation === citationKey && (
                            <span className="text-slate-400">
                              Opening...
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          </div>
        ))}

        {sending && (
          <div className="flex justify-start">
            <div className="rounded-2xl rounded-bl-md border border-slate-800 bg-slate-900 px-4 py-3">
              <div className="flex items-center gap-2 text-sm text-slate-400">
                <span className="h-2 w-2 animate-pulse rounded-full bg-blue-400" />
                Northstar AI is analyzing your document...
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Error notifications */}
      {documentError && (
        <div
          role="alert"
          className="mx-5 mb-3 rounded-lg border border-red-500/20 bg-red-500/5 p-3 text-sm text-red-300"
        >
          {documentError}
        </div>
      )}

      {/* Message composer */}
      <footer className="border-t border-slate-800 bg-slate-900/40 p-4 sm:p-5">
        <form
          onSubmit={handleSendMessage}
          className="flex items-end gap-3"
        >
          <div className="min-w-0 flex-1">
            <textarea
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder={
                selectedDocument
                  ? "Ask a question about this document..."
                  : "Select a processed document first..."
              }
              disabled={!selectedDocument || sending}
              maxLength={2000}
              rows={2}
              className="max-h-40 min-h-14 w-full resize-y rounded-xl border border-slate-700 bg-slate-950 px-4 py-3 text-sm leading-relaxed text-white outline-none placeholder:text-slate-500 transition focus:border-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
            />

            <p className="mt-1.5 text-right text-[10px] text-slate-500">
              {question.length}/2000
            </p>
          </div>

          <button
            type="submit"
            disabled={
              !selectedDocument ||
              !question.trim() ||
              question.trim().length > 2000 ||
              sending
            }
            className="mb-6 flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-xl text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-40"
            aria-label="Send message"
            title="Send message"
          >
            ↑
          </button>
        </form>

        <p className="mt-2 text-center text-[10px] text-slate-500">
          Answers are generated from the selected document and may
          require verification against the cited pages.
        </p>
      </footer>
    </section>
  );
}
