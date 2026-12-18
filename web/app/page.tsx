import { ChatApp } from "@/components/chat/ChatApp";
import { MascotProvider } from "@/components/mascot/MascotProvider";
import { Stage } from "@/components/stage/Stage";

export default function Home() {
  return (
    <MascotProvider>
      <Stage>
        <ChatApp />
      </Stage>
    </MascotProvider>
  );
}
