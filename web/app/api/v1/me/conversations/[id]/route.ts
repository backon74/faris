import { conversationMessages, isSignedIn, unauthorized } from "@/mocks/student";

// Mock of GET /me/conversations/{id}.
export async function GET(request: Request, { params }: RouteContext<"/api/v1/me/conversations/[id]">) {
  if (!isSignedIn(request)) return unauthorized();
  const messages = conversationMessages((await params).id);
  return messages
    ? Response.json(messages)
    : Response.json({ detail: "Conversation not found" }, { status: 404 });
}
