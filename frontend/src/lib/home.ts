/** Each role's home page: what the TalentPath logo opens and where "/" leads.
 * Administrators manage access and do not learn here (People); a tester starts on Testing; everyone else on Overview. */
export function homePath(role: string | null | undefined): string {
  if (role === "admin") return "/people";
  if (role === "tester") return "/testing";
  return "/";
}
