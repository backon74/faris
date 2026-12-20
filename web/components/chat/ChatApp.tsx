"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Notice } from "@/components/account/Notice";
import { ProfileScreen } from "@/components/account/ProfileScreen";
import { SignIn } from "@/components/account/SignIn";
import { useLanguage } from "@/components/LanguageProvider";
import { useMascot } from "@/components/mascot/MascotProvider";
import { MascotSlot } from "@/components/mascot/MascotSlot";
import type { View } from "@/components/stage/engine";
import { useStage } from "@/components/stage/Stage";
import { Toast } from "@/components/ui/Toast";
import { ApiError, getConversation, getConversations, transcribe } from "@/lib/api";
import { glide, leave } from "@/lib/motion";
import { getRole, getToken, signOut } from "@/lib/session";
import { fromSaved, isWaiting, useChat, type Chat, type Turn } from "@/lib/useChat";
import type { ConversationSummary } from "@shared/api";
import { useRecorder } from "@/lib/useRecorder";
import { useSpeech } from "@/lib/useSpeech";
import styles from "./ChatApp.module.css";
import { Composer } from "./Composer";
import { Conversation } from "./Conversation";
import { Header } from "./Header";
import { Questions } from "./Questions";
import { Sidebar, type ChatItem } from "./Sidebar";
import { Splash } from "./Splash";

type ScreenName = "splash" | "notice" | "signIn" | "profile" | "chat";

const AGREED_KEY = "faris_notice_agreed";
const TOAST_MS = 5000;

/** On a phone, focus would open the keyboard over the answer. */
const hasKeyboard = () => window.matchMedia("(pointer: fine)").matches;

export function ChatApp() {
  const { language, t, switchLanguage } = useLanguage();
  const { state: mascot, send } = useMascot();
  const { engine } = useStage();

  const [screen, setScreen] = useState<ScreenName>("splash");
  const [menuOpen, setMenuOpen] = useState(false);
  const [agreed, setAgreed] = useState(false);
  const [signedIn, setSignedIn] = useState(false);
  const [staff, setStaff] = useState(false);
  const [savedChats, setSavedChats] = useState<ConversationSummary[]>([]);
  const [draft, setDraft] = useState("");
  const [spoken, setSpoken] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [toast, setToast] = useState({ text: "", visible: false });

  const { chat, busy, open, ask, remove } = useChat(language, send);
  const input = useRef<HTMLInputElement>(null);
  const composer = useRef<HTMLDivElement>(null);
  /** Where the question box was before it moves. */
  const boxBefore = useRef<DOMRect>(null);

  const last = chat.turns.at(-1);
  const empty = !last;

  // --- The scene follows the screen, the chat and the mascot state. ---

  const view: View =
    screen === "splash"
      ? "splash"
      : screen !== "chat"
        ? "panel"
        : empty
          ? "start"
          : isWaiting(last)
            ? "think"
            : "chat";
  useEffect(() => engine?.set(view, mascot, language === "ar"), [engine, view, mascot, language]);

  // Staff see a way to their dashboard. The backend checks the role itself.
  useEffect(() => {
    let live = true;
    (signedIn ? getRole() : Promise.resolve(null)).then((role) => live && setStaff(role !== null));
    return () => {
      live = false;
    };
  }, [signedIn]);

  // --- Messages at the bottom ---

  const show = useCallback((text: string) => setToast({ text, visible: true }), []);
  useEffect(() => {
    if (!toast.visible) return;
    const timer = setTimeout(() => setToast((now) => ({ ...now, visible: false })), TOAST_MS);
    return () => clearTimeout(timer);
  }, [toast]);

  // --- Screens ---

  const go = useCallback(async (next: ScreenName) => {
    setMenuOpen(false);
    await leave();
    setScreen(next);
  }, []);

  useEffect(() => {
    if (screen === "chat") {
      if (hasKeyboard()) input.current?.focus({ preventScroll: true });
    } else {
      document.querySelector<HTMLElement>("[data-autofocus]")?.focus({ preventScroll: true });
    }
  }, [screen]);

  useLayoutEffect(() => {
    if (composer.current && boxBefore.current) glide(composer.current, boxBefore.current);
    boxBefore.current = null;
  }, [empty]);

  const rememberBox = () => {
    boxBefore.current = composer.current?.getBoundingClientRect() ?? null;
  };

  // --- Account ---

  const loadChats = useCallback(async () => {
    try {
      setSavedChats(await getConversations());
    } catch {
      setSavedChats([]); // The chats panel then shows no saved chats.
    }
  }, []);

  useEffect(() => {
    // Read after the first render, because the server cannot see this storage.
    try {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setAgreed(localStorage.getItem(AGREED_KEY) === "1");
    } catch {
      // The browser blocks storage, so the notice is shown every time.
    }
    getToken().then((token) => {
      if (!token) return;
      setSignedIn(true);
      loadChats();
    });
  }, [loadChats]);

  function agree() {
    if (!agreed) {
      setAgreed(true);
      try {
        localStorage.setItem(AGREED_KEY, "1");
      } catch {
        // Nothing to do: the notice comes back on the next visit.
      }
    }
    go("chat");
  }

  async function leaveAccount() {
    await signOut();
    setSignedIn(false);
    setSavedChats([]);
    await openChat();
    show(t.toast.signedOut);
  }

  // --- Chat ---

  // Chats of this visit come first. The saved ones come from the server.
  const [visited, setVisited] = useState<Chat[]>([]);
  const keepChat = () => {
    if (empty) return;
    setVisited((all) => [chat, ...all.filter(({ id }) => id !== chat.id)]);
  };
  const current = empty ? [] : [chat];
  const local = [...current, ...visited].filter(
    ({ id }, index, all) => all.findIndex((other) => other.id === id) === index,
  );
  // A chat of this visit that the server saved is listed once, as the local one.
  const known = new Set(local.map(({ id, conversationId }) => conversationId ?? id));
  const chats: ChatItem[] = [
    ...local.map(({ id, turns }) => ({ id, title: turns[0].question })),
    ...savedChats
      .filter(({ id }) => !known.has(id))
      .map(({ id, first_question }) => ({ id, title: first_question })),
  ];

  async function selectChat(id: string) {
    const open = local.find((item) => item.id === id);
    if (open) return openChat(open);
    try {
      await openChat(fromSaved(id, await getConversation(id)));
    } catch {
      show(t.toast.chatFailed);
    }
  }

  async function openChat(next?: Chat) {
    speech.stop();
    recorder.cancel();
    keepChat();
    setMenuOpen(false);
    await leave();
    rememberBox();
    open(next);
    setDraft("");
    setSpoken(false);
    setScreen("chat");
    if (hasKeyboard()) input.current?.focus({ preventScroll: true });
  }

  async function submit(text: string, replaces?: string) {
    const question = text.trim();
    if (busy) return;
    if (!question) {
      input.current?.focus();
      return;
    }
    speech.stop();
    setDraft("");
    setSpoken(false);
    if (empty) {
      await leave();
      rememberBox();
    }
    ask(question, replaces);
    if (hasKeyboard()) input.current?.focus({ preventScroll: true });
  }

  function edit(turn: Turn) {
    if (chat.turns.length === 1) rememberBox();
    remove(turn.id);
    changeDraft(turn.question);
    input.current?.focus();
  }

  function changeDraft(text: string) {
    setDraft(text);
    if (!text) setSpoken(false);
    send({ type: text ? "input_started" : "input_cleared" });
  }

  // --- Voice ---

  const voiceLevel = useRef(0);
  const setLevel = (level: number) => {
    voiceLevel.current = level;
    engine?.setLevel(level);
  };

  const recorder = useRecorder({
    onLevel: setLevel,
    onTooShort: () => show(t.toast.tooShort),
    onBlocked: () => show(t.toast.micBlocked),
    onRecorded: async (recording) => {
      setTranscribing(true);
      try {
        const { text } = await transcribe(recording);
        if (!text.trim()) throw new Error("The recording has no words");
        changeDraft(text.trim());
        setSpoken(true);
      } catch (error) {
        const off = error instanceof ApiError && error.status === 503;
        show(off ? t.toast.micOff : t.toast.micFailed);
      }
      setTranscribing(false);
      // The student reads the text before sending it.
      requestAnimationFrame(() => input.current?.focus({ preventScroll: true }));
    },
  });
  const talking = recorder.state === "recording";
  useEffect(() => {
    send({ type: talking ? "talk_started" : "talk_ended" });
  }, [talking, send]);

  const speech = useSpeech({
    onLevel: setLevel,
    onStart: () => send({ type: "speech_started" }),
    onEnd: () => send({ type: "answer_timeout" }),
    onFailed: () => show(t.toast.noVoice),
  });

  return (
    <div className={styles.shell}>
      <Sidebar
        open={menuOpen}
        signedIn={signedIn}
        chats={chats}
        currentId={chat.id}
        onClose={useCallback(() => setMenuOpen(false), [])}
        onNewChat={() => (agreed ? openChat() : go("notice"))}
        onSelect={selectChat}
        onSignIn={() => go("signIn")}
        onSignOut={leaveAccount}
        onAbout={() => go("notice")}
      />

      <div className={styles.page} inert={menuOpen}>
        <Header
          signedIn={signedIn}
          staff={staff}
          menuOpen={menuOpen}
          onHome={() => go("splash")}
          onMenu={() => setMenuOpen(true)}
          onSignIn={() => go("signIn")}
          onProfile={() => go("profile")}
        />

        {screen === "splash" && <Splash onStart={() => go(agreed ? "chat" : "notice")} />}
        {screen === "notice" && <Notice agreed={agreed} onDone={agree} />}
        {screen === "signIn" && (
          <SignIn
            onSignedIn={() => {
              setSignedIn(true);
              loadChats();
              show(t.toast.signedIn);
              go(agreed ? "chat" : "notice");
            }}
            onGuest={() => go(agreed ? "chat" : "notice")}
          />
        )}
        {screen === "profile" && (
          <ProfileScreen
            onBack={() => go(agreed ? "chat" : "notice")}
            onDeleted={() => show(t.profile.deleted)}
            onSaved={({ preferred_language }) => {
              if (preferred_language && preferred_language !== language) switchLanguage();
              show(t.profile.saved);
            }}
          />
        )}
        {screen === "chat" && (
          <main className={styles.chat}>
            {empty ? (
              <h1 className={`arrive ${styles.title}`} data-leaves>
                {t.start.title}
              </h1>
            ) : (
              <>
                <h1 className="sr-only" dir="auto">
                  {chat.turns[0].question}
                </h1>
                <Conversation
                  turns={chat.turns}
                  speech={speech}
                  onAsk={(answer) => submit(answer)}
                  onRetry={(turn) => submit(turn.question, turn.id)}
                  onEdit={edit}
                  onCopied={() => show(t.toast.copied)}
                />
              </>
            )}
            <MascotSlot state={mascot} />
            <div ref={composer} className={styles.dock} data-over={view === "chat"}>
              <Composer
                inputRef={input}
                value={draft}
                onChange={changeDraft}
                onSubmit={() => submit(draft)}
                recorder={recorder}
                level={voiceLevel}
                transcribing={transcribing}
                spoken={spoken}
              />
            </div>
            {empty && <Questions onAsk={(question) => submit(question)} />}
          </main>
        )}

        <Toast {...toast} />
      </div>
    </div>
  );
}
