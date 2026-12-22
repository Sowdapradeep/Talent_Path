/** /api/chat (backend/app/core/chat.py): two-way conversations along the reporting chain. */

/** college: only in GET /api/chat/contacts (null for people without one). */
export type ChatPerson = { id: number; name: string; role: string; role_name: string; college?: string | null };

export type ChatMessage = { id: number; mine: boolean; body: string; sent_at: string; read: boolean };

/** GET /api/chat/conversations: one row per person, newest first. */
export type Conversation = { person: ChatPerson; last: ChatMessage; unread: number; can_reply: boolean };

/** GET /api/chat/{user_id}: the newest messages, oldest first. Opening it marks it read. */
export type ChatThread = { person: ChatPerson; can_reply: boolean; messages: ChatMessage[] };
