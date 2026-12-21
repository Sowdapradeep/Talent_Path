/** POST /api/passport/security/{action} (backend/app/api/routes/passport.py). Each action answers with one of these:
 *  setup -> secret, uri and codes · regenerate -> codes · email/phone -> sent · cancel -> cancelled · the rest -> logout */
export type SecurityReply = {
  secret?: string; uri?: string; codes?: string[];
  sent?: boolean; cancelled?: boolean; logout?: boolean;
};

/** GET /api/passport/security: two-factor state, delivery channels, active sessions and the account history */
export type SecurityInfo = {
  remaining_codes: number; factor: boolean; email: boolean; sms: boolean; phone_verified: boolean;
  sessions: { current: boolean; start: string; expires: string }[];
  history: { action: string; date: string; actor: number | null }[];
};
