
import api from "./api";
import type { RAGCitation } from "./rag";

// ============================================================
// TYPES
// ============================================================

export interface Conversation {
  id: number;
  user_id: number;
  organization_id: number | null;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationMessage {
  id: number;
  conversation_id: number;
  role: "user" | "assistant";
  content: string;
  citations: RAGCitation[] | null;
  document_id: number | null;
  created_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: ConversationMessage[];
}

export interface CreateConversationRequest {
  title?: string;
  organization_id?: number | null;
}

export interface RenameConversationRequest {
  title: string;
}

export interface SendConversationMessageRequest {
  question: string;
  document_id: number;
}

export interface ConversationTurnResponse {
  user_message: ConversationMessage;
  assistant_message: ConversationMessage;
}

export interface DeleteConversationResponse {
  message: string;
  conversation_id: number;
}

// ============================================================
// CREATE CONVERSATION
// ============================================================

export async function createConversation(
  payload: CreateConversationRequest = {}
): Promise<Conversation> {
  const response = await api.post<Conversation>(
    "/conversations/",
    payload
  );

  return response.data;
}

// ============================================================
// LIST CONVERSATIONS
// ============================================================

export async function getConversations(
  organizationId?: number
): Promise<Conversation[]> {
  const response = await api.get<Conversation[]>(
    "/conversations/",
    {
      params:
        organizationId !== undefined
          ? { organization_id: organizationId }
          : undefined,
    }
  );

  return response.data;
}

// ============================================================
// GET CONVERSATION WITH MESSAGES
// ============================================================

export async function getConversation(
  conversationId: number
): Promise<ConversationDetail> {
  validateConversationId(conversationId);

  const response = await api.get<ConversationDetail>(
    `/conversations/${conversationId}`
  );

  return response.data;
}

// ============================================================
// RENAME CONVERSATION
// ============================================================

export async function renameConversation(
  conversationId: number,
  payload: RenameConversationRequest
): Promise<Conversation> {
  validateConversationId(conversationId);

  const response = await api.patch<Conversation>(
    `/conversations/${conversationId}`,
    payload
  );

  return response.data;
}

// ============================================================
// DELETE CONVERSATION
// ============================================================

export async function deleteConversation(
  conversationId: number
): Promise<DeleteConversationResponse> {
  validateConversationId(conversationId);

  const response = await api.delete<DeleteConversationResponse>(
    `/conversations/${conversationId}`
  );

  return response.data;
}

// ============================================================
// SEND MESSAGE AND RECEIVE PERSISTED RAG RESPONSE
// ============================================================

export async function sendConversationMessage(
  conversationId: number,
  payload: SendConversationMessageRequest
): Promise<ConversationTurnResponse> {
  validateConversationId(conversationId);

  const response = await api.post<ConversationTurnResponse>(
    `/conversations/${conversationId}/messages`,
    payload
  );

  return response.data;
}

// ============================================================
// VALIDATION
// ============================================================

function validateConversationId(conversationId: number): void {
  if (!Number.isInteger(conversationId) || conversationId <= 0) {
    throw new Error("Invalid conversation ID.");
  }
}
