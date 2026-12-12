import React from "react";
import {
  AbsoluteFill,
  Audio,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { color, serif, sans } from "../theme";
import { Eyebrow } from "../components/kit";
import { ChatShell, Bubble, ReviewCard, ToolStep, AgentPanel, type StepState } from "../components/ChatPanel";
import { fadeUp } from "../anim";

type Step = { name: string; result: string; run: number; done: number };

const STEPS: Step[] = [
  { name: "read_invoice()", result: "invoice.pdf · €248.00", run: 170, done: 205 },
  { name: "match_supplier()", result: "Known payee ✓", run: 212, done: 250 },
  { name: "verify_iban()", result: "checksum valid", run: 258, done: 310 },
  { name: "check_balance()", result: "€4,820.50 ✓", run: 318, done: 372 },
];

const stateAt = (frame: number, s: Step): StepState =>
  frame >= s.done ? "done" : frame >= s.run ? "running" : "pending";

export const AskRaksha: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const showUser = frame >= 8;
  const showAgent = frame >= 60;
  const allDone = frame >= STEPS[STEPS.length - 1].done;
  const showSummary = frame >= 392;
  const showReview = frame >= 470;
  const spin = (frame * 14) % 360;

  return (
    <AbsoluteFill style={{ background: color.bg }}>
      <Sequence from={12}>
        <Audio src={staticFile("vo/askraksha.mp3")} />
      </Sequence>

      <div style={{ display: "flex", width: "100%", height: "100%", alignItems: "center", padding: "0 100px", gap: 60 }}>
        {/* left copy */}
        <div style={{ flex: 1 }}>
          <div style={fadeUp(frame, fps, 0)}>
            <Eyebrow>AGENTIC PAYMENT SAFETY</Eyebrow>
          </div>
          <h2
            style={{
              fontFamily: serif,
              fontSize: 72,
              fontWeight: 400,
              letterSpacing: "-3px",
              lineHeight: 1.08,
              color: color.inkSoft,
              margin: "22px 0 28px",
              ...fadeUp(frame, fps, 8),
            }}
          >
            Ask Raksha
            <br />
            before you
            <br />
            <em style={{ fontStyle: "normal", color: color.serifAccent }}>send money.</em>
          </h2>
          <p
            style={{
              fontFamily: sans,
              fontSize: 21,
              lineHeight: 1.8,
              color: "#768277",
              maxWidth: 540,
              margin: 0,
              ...fadeUp(frame, fps, 16),
            }}
          >
            The assistant works like an agent: it reads the invoice, matches the
            payee, validates the IBAN and checks your balance &mdash; showing every
            step. It can draft a payment, but it never sends on its own.
          </p>
        </div>

        {/* right chat */}
        <div style={fadeUp(frame, fps, 4)}>
          <ChatShell width={520} height={860}>
            {showUser && (
              <Bubble who="user" style={fadeUp(frame, fps, 8)}>
                Can you help me pay this invoice? &euro;248 to Lumi&egrave;re &Eacute;lectricit&eacute;.
              </Bubble>
            )}

            {showAgent && (
              <div style={fadeUp(frame, fps, 60)}>
                <AgentPanel done={allDone}>
                  {STEPS.map((s) => (
                    <ToolStep
                      key={s.name}
                      name={s.name}
                      result={s.result}
                      state={stateAt(frame, s)}
                      spin={spin}
                    />
                  ))}
                </AgentPanel>
              </div>
            )}

            {showSummary && (
              <Bubble who="assistant" style={fadeUp(frame, fps, 392)}>
                Everything checks out &mdash; the IBAN and amount match the invoice,
                and the payee is one you&rsquo;ve paid before. Here&rsquo;s a draft
                for you to review.
              </Bubble>
            )}

            {showReview && (
              <div style={fadeUp(frame, fps, 470)}>
                <ReviewCard confirmed={false} />
              </div>
            )}
          </ChatShell>
        </div>
      </div>
    </AbsoluteFill>
  );
};
