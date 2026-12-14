import { describe, expect, it } from "vitest";

import { passwordStrength } from "./password";

describe("passwordStrength", () => {
  it("shows nothing before you type", async () => {
    expect((await passwordStrength("")).score).toBe(0);
  });

  it("calls anything under 8 characters too short", async () => {
    expect((await passwordStrength("abc123!")).label).toBe("Too short");
  });

  it.each([
    ["Password1!", "Weak"],
    ["Qwerty123456", "Weak"],
    ["citadelapp", "Fair"],
    ["correct horse battery", "Strong"],
  ])("rates %s as %s", async (password, label) => {
    expect((await passwordStrength(password)).label).toBe(label);
  });

  it("knows a common password when it sees one", async () => {
    expect((await passwordStrength("Qwerty123456")).hint).toBe("This is a commonly used password.");
  });

  it("treats your own name as easy to guess", async () => {
    const withoutName = await passwordStrength("eesha2026");
    const withName = await passwordStrength("eesha2026", ["Eesha Shahid", "eesha@acme.com"]);

    expect(withName.score).toBeLessThan(withoutName.score);
    expect(withName.hint).toBe("Don't use your name or email in your password.");
  });
});