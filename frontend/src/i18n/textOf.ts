/** The backend may be newer than this page and send codes that it does not know. */
export function textOf<Code extends string>(
  texts: Record<Code, string>,
  code: Code,
  ifUnknown: string,
): string {
  return (texts as Partial<Record<string, string>>)[code] ?? ifUnknown;
}
