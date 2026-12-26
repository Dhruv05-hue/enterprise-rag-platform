
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from "react";

import { useParams } from "react-router-dom";

import {
  createConversation,
  deleteConversation,
  getConversation,
  getConversations,
  renameConversation,
  sendConversationMessage,
  type Conversation,
  type ConversationMessage,
} from "../../services/conversations";

import {
  getOrganizationDocuments,
  type OrganizationDocumentItem,
} from "../../services/organizationDocuments";

import { downloadDocument } from "../../services/documents";

import type { RAGCitation } from "../../services/rag";

import { validateAndDeduplicateCitations } from "../../utils/citationUtils";

interface ChatMessage extends ConversationMessage {
  sourceFilename?: string;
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

  if (Number.isNaN(date.getTime())) {
    return "Unknown date";
  }

  return date.toLocaleDateString();
}

export default function OrganizationChatPage() {
  const { organizationId } = useParams<{
    organizationId: string;
  }>();

  const parsedOrganizationId = Number(organizationId);

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConversation, setActiveConversation] =
    useState<Conversation | null>(null);

  const [documents, setDocuments] = useState<
    OrganizationDocumentItem[]
  >([]);

  const [selectedDocumentId, setSelectedDocumentId] = useState("");

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");

  const [loadingConversations, setLoadingConversations] = useState(true);
  const [loadingDocuments, setLoadingDocuments] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [sending, setSending] = useState(false);

  const [error, setError] = useState("");
  const [openingCitation, setOpeningCitation] = useState<string | null>(
    null
  );

  const activePopupRef = useRef<Window | null>(null);
  const objectUrlsRef = useRef<Set<string>>(new Set());
  const messagesContainerRef = useRef<HTMLDivElement | null>(null);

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

  // ----------------------------------------------------------
  // LOAD ORGANIZATION CONVERSATION HISTORY
  // ----------------------------------------------------------

  const loadConversations = useCallback(async () => {
    if (
      !Number.isInteger(parsedOrganizationId) ||
      parsedOrganizationId <= 0
    ) {
      setError("Invalid organization ID.");
      setLoadingConversations(false);
      return;
    }

    try {
      setLoadingConversations(true);

      const result = await getConversations(parsedOrganizationId);

      setConversations(result);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoadingConversations(false);
    }
  }, [parsedOrganizationId]);

  // ----------------------------------------------------------
  // LOAD ORGANIZATION DOCUMENTS
  // ----------------------------------------------------------

  const loadDocuments = useCallback(async () => {
    if (
      !Number.isInteger(parsedOrganizationId) ||
      parsedOrganizationId <= 0
    ) {
      setError("Invalid organization ID.");
      setLoadingDocuments(false);
      return;
    }

    try {
      setLoadingDocuments(true);

      const response = await getOrganizationDocuments(
        parsedOrganizationId
      );

      setDocuments(response.documents);

      setSelectedDocumentId((current) => {
        const currentDocument = response.documents.find(
          (document) =>
            String(document.id) === current &&
            document.status === "processed"
        );

        if (currentDocument) {
          return current;
        }

        const firstProcessed = response.documents.find(
          (document) => document.status === "processed"
        );

        return firstProcessed ? String(firstProcessed.id) : "";
      });
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoadingDocuments(false);
    }
  }, [parsedOrganizationId]);

  useEffect(() => {
    setActiveConversation(null);
    setMessages([]);
    setConversations([]);
    setQuestion("");
    setSelectedDocumentId("");

    void loadConversations();
    void loadDocuments();
  }, [loadConversations, loadDocuments]);

  // ----------------------------------------------------------
  // CLEAN UP PDF RESOURCES
  // ----------------------------------------------------------

  useEffect(() => {
    return () => {
      activePopupRef.current?.close();

      objectUrlsRef.current.forEach((url) => {
        URL.revokeObjectURL(url);
      });

      objectUrlsRef.current.clear();
    };
  }, []);

  // ----------------------------------------------------------
  // AUTO-SCROLL TO LATEST MESSAGE
  // ----------------------------------------------------------

  useEffect(() => {
    const container = messagesContainerRef.current;

    if (!container) return;

    const frameId = requestAnimationFrame(() => {
      container.scrollTop = container.scrollHeight;
    });

    return () => cancelAnimationFrame(frameId);
  }, [messages, sending, loadingMessages]);

  // ----------------------------------------------------------
  // OPEN EXISTING CONVERSATION
  // ----------------------------------------------------------

  const handleOpenConversation = async (conversationId: number) => {
    if (sending || loadingMessages) {
      return;
    }

    try {
      setLoadingMessages(true);
      setError("");

      const conversation = await getConversation(conversationId);

      // Additional client-side consistency check.
      if (conversation.organization_id !== parsedOrganizationId) {
        throw new Error(
          "This conversation does not belong to the current organization."
        );
      }

      setActiveConversation(conversation);

      setMessages(
        conversation.messages.map((message) => ({
          ...message,
          citations: message.citations ?? null,
          sourceFilename:
            message.document_id !== null
              ? documents.find(
                  (document) => document.id === message.document_id
                )?.filename
              : undefined,
        }))
      );

      setQuestion("");
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoadingMessages(false);
    }
  };

  // ----------------------------------------------------------
  // CREATE NEW ORGANIZATION CONVERSATION
  // ----------------------------------------------------------

  const handleNewChat = async () => {
    if (sending || loadingMessages) {
      return;
    }

    try {
      setError("");

      const conversation = await createConversation({
        organization_id: parsedOrganizationId,
      });

      setConversations((previous) => [conversation, ...previous]);

      setActiveConversation(conversation);
      setMessages([]);
      setQuestion("");
    } catch (err) {
      setError(getApiError(err));
    }
  };

  // ----------------------------------------------------------
  // RENAME CONVERSATION
  // ----------------------------------------------------------

  const handleRenameConversation = async (
    conversation: Conversation
  ) => {
    if (sending || loadingMessages) {
      return;
    }

    const newTitle = window.prompt(
      "Enter a new conversation name:",
      conversation.title
    );

    if (newTitle === null || !newTitle.trim()) {
      return;
    }

    try {
      setError("");

      const updated = await renameConversation(conversation.id, {
        title: newTitle.trim(),
      });

      setConversations((previous) =>
        previous.map((item) =>
          item.id === updated.id ? updated : item
        )
      );

      setActiveConversation((previous) =>
        previous?.id === updated.id ? updated : previous
      );
    } catch (err) {
      setError(getApiError(err));
    }
  };

  // ----------------------------------------------------------
  // DELETE CONVERSATION
  // ----------------------------------------------------------

  const handleDeleteConversation = async (
    conversationId: number
  ) => {
    if (sending || loadingMessages) {
      return;
    }

    const confirmed = window.confirm(
      "Are you sure you want to delete this organization conversation? Its messages will also be deleted."
    );

    if (!confirmed) {
      return;
    }

    try {
      setError("");

      await deleteConversation(conversationId);

      setConversations((previous) =>
        previous.filter((item) => item.id !== conversationId)
      );

      if (activeConversation?.id === conversationId) {
        setActiveConversation(null);
        setMessages([]);
        setQuestion("");
      }
    } catch (err) {
      setError(getApiError(err));
    }
  };

  // ----------------------------------------------------------
  // OPEN CITATION IN AUTHORIZED PDF
  // ----------------------------------------------------------

  const handleOpenCitation = async (
    citation: RAGCitation,
    messageId: number
  ) => {
    const sourceDocument = documents.find(
      (document) => document.id === citation.document_id
    );

    if (
      !sourceDocument ||
      !Number.isInteger(citation.page_number) ||
      citation.page_number === null ||
      citation.page_number <= 0 ||
      openingCitation !== null
    ) {
      return;
    }

    const popup = window.open("", "_blank");

    if (!popup) {
      setError(
        "Your browser blocked the PDF window. Allow pop-ups and try again."
      );
      return;
    }

    activePopupRef.current = popup;

    const citationKey = `${messageId}:${citation.chunk_id}`;

    setOpeningCitation(citationKey);
    setError("");

    try {
      popup.document.title = "Opening document...";
      popup.document.body.innerHTML =
        "<p style='font-family:sans-serif;padding:24px;'>Loading authorized PDF...</p>";

      const pdfBlob = await downloadDocument(citation.document_id);

      if (pdfBlob.type && !pdfBlob.type.includes("pdf")) {
        throw new Error("The server did not return a PDF document.");
      }

      const objectUrl = URL.createObjectURL(pdfBlob);

      objectUrlsRef.current.add(objectUrl);

      popup.location.href = `${objectUrl}#page=${citation.page_number}`;
    } catch (err) {
      popup.close();
      activePopupRef.current = null;
      setError(getApiError(err));
    } finally {
      setOpeningCitation(null);
    }
  };

  // ----------------------------------------------------------
  // SEND MESSAGE
  // ----------------------------------------------------------

  const handleSendMessage = async (
    event: FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();

    const trimmedQuestion = question.trim();

    if (
      !trimmedQuestion ||
      !selectedDocument ||
      sending ||
      loadingMessages ||
      trimmedQuestion.length > 2000
    ) {
      return;
    }

    try {
      setSending(true);
      setError("");

      let conversation = activeConversation;

      // Automatically create a persistent conversation if necessary.
      if (!conversation) {
        conversation = await createConversation({
          organization_id: parsedOrganizationId,
        });

        setActiveConversation(conversation);

        setConversations((previous) => [
          conversation!,
          ...previous,
        ]);
      }

      const response = await sendConversationMessage(
        conversation.id,
        {
          question: trimmedQuestion,
          document_id: selectedDocument.id,
        }
      );

      const validCitations = validateAndDeduplicateCitations(
        response.assistant_message.citations ?? [],
        selectedDocument.id
      );

      const userMessage: ChatMessage = {
        ...response.user_message,
        sourceFilename: selectedDocument.filename,
      };

      const assistantMessage: ChatMessage = {
        ...response.assistant_message,
        citations: validCitations,
        sourceFilename: selectedDocument.filename,
      };

      setMessages((previous) => [
        ...previous,
        userMessage,
        assistantMessage,
      ]);

      setQuestion("");

      // Refresh organization conversation history.
      const updatedConversations = await getConversations(
        parsedOrganizationId
      );

      setConversations(updatedConversations);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setSending(false);
    }
  };

  // ----------------------------------------------------------
  // RENDER
  // ----------------------------------------------------------

  return (
    <section className="flex h-[calc(100dvh-12rem)] min-h-[500px] flex-col overflow-hidden rounded-2xl border border-slate-800 bg-slate-950 lg:flex-row">

      {/* Conversation history sidebar */}
      <aside className="flex w-full min-h-0 shrink-0 flex-col border-b border-slate-800 bg-slate-900/60 lg:w-72 lg:border-b-0 lg:border-r">

        <div className="shrink-0 border-b border-slate-800 p-4">
          <div className="mb-4">
            <h2 className="text-lg font-bold text-white">
              Conversations
            </h2>

            <p className="mt-1 text-xs text-slate-400">
              Organization AI chat history
            </p>
          </div>

          <button
            type="button"
            onClick={() => void handleNewChat()}
            disabled={sending || loadingMessages}
            className="w-full rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:opacity-50"
          >
            + New conversation
          </button>
        </div>

        <div className="max-h-64 min-h-0 flex-1 space-y-2 overflow-y-auto p-3 lg:max-h-none">

          {loadingConversations && (
            <p className="p-3 text-sm text-slate-400">
              Loading conversations...
            </p>
          )}

          {!loadingConversations && conversations.length === 0 && (
            <p className="p-3 text-center text-sm text-slate-500">
              No organization conversations yet.
            </p>
          )}

          {conversations.map((conversation) => (
            <div
              key={conversation.id}
              className={`group rounded-xl border p-3 transition ${
                activeConversation?.id === conversation.id
                  ? "border-blue-500/40 bg-blue-500/10"
                  : "border-transparent hover:border-slate-700 hover:bg-slate-800/70"
              }`}
            >
              <button
                type="button"
                onClick={() =>
                  void handleOpenConversation(conversation.id)
                }
                disabled={sending || loadingMessages}
                className="w-full text-left disabled:opacity-50"
              >
                <p className="truncate text-sm font-medium text-slate-200">
                  {conversation.title}
                </p>

                <p className="mt-1 text-[11px] text-slate-500">
                  {formatDate(conversation.updated_at)}
                </p>
              </button>

              <div className="mt-2 flex gap-3">
                <button
                  type="button"
                  onClick={() =>
                    void handleRenameConversation(conversation)
                  }
                  disabled={sending || loadingMessages}
                  className="text-[11px] text-slate-400 transition hover:text-blue-300 disabled:opacity-40"
                >
                  Rename
                </button>

                <button
                  type="button"
                  onClick={() =>
                    void handleDeleteConversation(conversation.id)
                  }
                  disabled={sending || loadingMessages}
                  className="text-[11px] text-slate-400 transition hover:text-red-300 disabled:opacity-40"
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      </aside>

      {/* Main chat */}
      <div className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">

        {/* Chat header */}
        <header className="flex shrink-0 flex-col justify-between gap-4 border-b border-slate-800 p-5 sm:flex-row sm:items-center">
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

          <span className="w-fit rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-1.5 text-xs text-emerald-300">
            Organization workspace
          </span>
        </header>

        {/* Document selector */}
        <div className="shrink-0 border-b border-slate-800 bg-slate-900/40 p-5">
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
                  setSelectedDocumentId(event.target.value)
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

              <span>
                {formatFileSize(selectedDocument.file_size)}
              </span>

              <span>
                Uploaded {formatDate(selectedDocument.created_at)}
              </span>
            </div>
          )}

          {!loadingDocuments && processedDocuments.length === 0 && (
            <p className="mt-3 text-xs text-amber-300">
              No processed organization documents are available.
              Upload and process a document before starting a conversation.
            </p>
          )}
        </div>

        {/* Conversation messages */}
        <div
          ref={messagesContainerRef}
          className="flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto overscroll-contain p-5"
        >
          {loadingMessages && (
            <div className="py-10 text-center text-sm text-slate-400">
              Loading conversation...
            </div>
          )}

          {!loadingMessages && messages.length === 0 && (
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
                Your conversations will be saved automatically.
              </p>

              {!selectedDocument && (
                <p className="mt-5 text-xs text-slate-500">
                  Select a knowledge source to get started.
                </p>
              )}
            </div>
          )}

          {messages.map((message) => {
            const sourceDocument = message.document_id
              ? documents.find(
                  (document) => document.id === message.document_id
                )
              : null;

            return (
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
                      : "rounded-bl-md border border-slate-800 bg-slate-900 text-slate-200"
                  }`}
                >
                  <p className="mb-2 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                    {message.role === "user" ? "You" : "Northstar AI"}
                  </p>

                  <p className="whitespace-pre-wrap text-sm leading-7">
                    {message.content}
                  </p>

                  {message.citations && message.citations.length > 0 && (
                    <div className="mt-4 border-t border-slate-700 pt-3">
                      <p className="mb-2 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                        Verified sources
                      </p>

                      <p className="mb-3 truncate text-xs text-slate-500">
                        {message.sourceFilename ||
                          sourceDocument?.filename ||
                          "Organization document"}
                      </p>

                      <div className="flex flex-wrap gap-2">
                        {message.citations.map((citation) => {
                          const citationKey =
                            `${message.id}:${citation.chunk_id}`;

                          const canOpen =
                            citation.page_number !== null &&
                            citation.page_number > 0 &&
                            documents.some(
                              (document) =>
                                document.id === citation.document_id
                            );

                          return (
                            <button
                              key={`${citation.document_id}-${citation.chunk_id}-${citation.page_number}`}
                              type="button"
                              disabled={
                                !canOpen || openingCitation !== null
                              }
                              onClick={() =>
                                void handleOpenCitation(
                                  citation,
                                  message.id
                                )
                              }
                              title={
                                canOpen
                                  ? `Open source page ${citation.page_number}`
                                  : "Page or document unavailable"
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
            );
          })}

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
        {error && (
          <div
            role="alert"
            className="mx-5 mb-3 shrink-0 rounded-lg border border-red-500/20 bg-red-500/5 p-3 text-sm text-red-300"
          >
            {error}
          </div>
        )}

        {/* Message composer */}
        <footer className="shrink-0 border-t border-slate-800 bg-slate-900/40 p-4 sm:p-5">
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
                disabled={
                  !selectedDocument ||
                  sending ||
                  loadingMessages
                }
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
                sending ||
                loadingMessages
              }
              className="mb-6 flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-xl text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-40"
              aria-label="Send message"
              title="Send message"
            >
              ↑
            </button>
          </form>

          <p className="mt-2 text-center text-[10px] text-slate-500">
            Conversations are saved securely to this organization's workspace.
            Answers should be verified against the cited pages.
          </p>
        </footer>
      </div>
    </section>
  );
}
