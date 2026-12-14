import type { ZxcvbnFactory } from "@zxcvbn-ts/core";

export const MIN_PASSWORD_LENGTH = 8;

export type Strength = {
  /** 0 = nothing typed, 1 = weak, 2 = fair, 3 = good, 4 = strong. */
  score: 0 | 1 | 2 | 3 | 4;
  label: string;
  hint: string;
};

export const NO_STRENGTH: Strength = { score: 0, label: "", hint: "" };

let checker: Promise<ZxcvbnFactory> | undefined;

/**
 * Downloads zxcvbn and its word lists the first time it's needed, then reuses it.
 * Until then, people who never type a password never download it.
 */
export function loadPasswordChecker(): Promise<ZxcvbnFactory> {
  checker ??= Promise.all([
    import("@zxcvbn-ts/core"),
    import("@zxcvbn-ts/language-common"),
    import("@zxcvbn-ts/language-en"),
  ])
    .then(
      ([core, common, english]) =>
        new core.ZxcvbnFactory({
          translations: {
            ...english.translations,
            warnings: {
              ...english.translations.warnings,
              userInputs: "Don't use your name or email in your password.",
            },
          },
          graphs: common.adjacencyGraphs,
          dictionary: { ...common.dictionary, ...english.dictionary },
        }),
    )
    .catch((error) => {
      checker = undefined; // let the next call try again
      throw error;
    });
  return checker;
}

const LABELS = ["Weak", "Weak", "Fair", "Good", "Strong"] as const;

/**
 * Estimates how hard a password is to guess.
 * `userInputs` are words an attacker would try first, like the person's name or email.
 * It only guides people while they type. The API decides what's allowed.
 */
export async function passwordStrength(password: string, userInputs: string[] = []): Promise<Strength> {
  if (password.length === 0) return NO_STRENGTH;
  if (password.length < MIN_PASSWORD_LENGTH) {
    return { score: 1, label: "Too short", hint: `Use at least ${MIN_PASSWORD_LENGTH} characters.` };
  }

  const zxcvbn = await loadPasswordChecker();
  // "Eesha Shahid" and "eesha@acme.com" become "eesha", "shahid", "acme", "com".
  const words = userInputs.flatMap((input) => input.toLowerCase().split(/[^a-z0-9]+/)).filter(Boolean);
  const result = zxcvbn.check(password, words);
  const score = Math.max(1, result.score) as Strength["score"];
  if (score === 4) return { score, label: "Strong", hint: "" };
  const hint =
    result.feedback.warning ??
    result.feedback.suggestions[0] ??
    "A little longer would make it even stronger.";
  return { score, label: LABELS[result.score], hint };
}