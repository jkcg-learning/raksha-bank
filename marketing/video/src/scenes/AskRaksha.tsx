import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate } from "remotion";
import { color, serif, sans } from "../theme";
import { Eyebrow } from "../components/kit";
import { ChatShell, Bubble, ReviewCard } from "../components/ChatPanel";
import { fadeUp } from "../anim";

const Thinking: React.FC<{ visible: number }> = ({ visible }) => (
  <Bubble who="assistant" style={{ opacity: visible, display: "flex", gap: 7 }}>
    {[0, 1, 2].map((i) => (
      <span key={i} style={{ width: 8, height: 8, borderRadius: "50%", background: "#9db583" }} />
    ))}
  </Bubble>
);

export const AskRaksha: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const showUser = frame >= 14;
  const thinking = interpolate(frame, [44, 50, 72, 78], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const showAssist = frame >= 80;
  const showReview = frame >= 136;

  return (
    <AbsoluteFill style={{ background: color.bg }}>
      <div style={{ display: "flex", width: "100%", height: "100%", alignItems: "center", padding: "0 110px", gap: 70 }}>
        {/* left copy */}
        <div style={{ flex: 1 }}>
          <div style={fadeUp(frame, fps, 0)}>
            <Eyebrow>PAYMENT SAFETY</Eyebrow>
          </div>
          <h2
            style={{
              fontFamily: serif,
              fontSize: 76,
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
              fontSize: 22,
              lineHeight: 1.8,
              color: "#768277",
              maxWidth: 560,
              margin: 0,
              ...fadeUp(frame, fps, 16),
            }}
          >
            Check an invoice, spot the signs of a scam, or pay a supplier &mdash; in
            plain language. The assistant can draft a payment, but it never moves
            money on its own.
          </p>
        </div>

        {/* right chat */}
        <div style={{ ...fadeUp(frame, fps, 4) }}>
          <ChatShell width={500} height={760}>
            {showUser && (
              <Bubble who="user" style={fadeUp(frame, fps, 14)}>
                Can you help me pay this invoice? &euro;248 to Lumi&egrave;re &Eacute;lectricit&eacute;.
              </Bubble>
            )}
            {thinking > 0.01 && !showAssist && <Thinking visible={thinking} />}
            {showAssist && (
              <Bubble who="assistant" style={fadeUp(frame, fps, 80)}>
                I compared the IBAN and amount to your uploaded invoice &mdash; they
                match, and the supplier looks familiar. Here&rsquo;s a draft for you
                to review.
              </Bubble>
            )}
            {showReview && (
              <div style={fadeUp(frame, fps, 136)}>
                <ReviewCard confirmed={false} />
              </div>
            )}
          </ChatShell>
        </div>
      </div>
    </AbsoluteFill>
  );
};
