import { isSignedIn, savedConversations, unauthorized } from "@/mocks/student";

// Mock of GET /me/conversations.
export async function GET(request: Request) {
  return isSignedIn(request) ? Response.json(savedConversations) : unauthorized();
}
