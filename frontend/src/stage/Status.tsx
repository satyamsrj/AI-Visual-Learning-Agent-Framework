import type { ClaimStatus, MatchStatus } from "../types.gen";

const TRUE: Record<ClaimStatus, [mark: string, text: string, help: string]> = {
  definition: ["≝", "Defined in the paper", "The paper defines this, so there is nothing to prove."],
  verified: ["✓", "Proved", "A computer algebra system proved both sides equal."],
  numerically_checked: ["≈", "Tested, not proved", "Both sides agreed at 50 or more random points. That isn't a proof."],
  unverifiable: ["?", "Not checked", "We can't check this kind of step."],
  contradicted: ["≠", "Our check disagrees", "We found numbers where the two sides differ. The mistake could be ours."],
};
const MATCH: Record<MatchStatus, [text: string, help: string]> = {
  human_confirmed: ["Matches the paper", "A person compared this with the original."],
  ai_only: ["Copied by AI", "AI copied this from the paper. No person has checked the copy."],
  disputed: ["May not match the paper", "Two AI copies disagreed."],
};

export function Status({ status, note }: { status?: ClaimStatus; note?: string | null }) {
  const [mark, text, help] = TRUE[status ?? "unverifiable"];
  return (
    <span className={`status ${status}`} title={[help, note].filter(Boolean).join(" ")}>
      <span aria-hidden>{mark}</span> {text}
    </span>
  );
}

export function Match({ match }: { match?: MatchStatus }) {
  const [text, help] = MATCH[match ?? "ai_only"];
  return <span className="status match" title={help}>{text}</span>;
}
