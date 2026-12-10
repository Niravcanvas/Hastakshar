import { describe, expect, it } from "vitest";
import { parseSpokenNumber } from "@/lib/numberWords";

describe("parseSpokenNumber", () => {
  it("parses English number words from 0 to 999", () => {
    expect(parseSpokenNumber("zero")).toBe(0);
    expect(parseSpokenNumber("four days")).toBe(4);
    expect(parseSpokenNumber("nineteen")).toBe(19);
    expect(parseSpokenNumber("twenty-four")).toBe(24);
    expect(parseSpokenNumber("one hundred twenty")).toBe(120);
    expect(parseSpokenNumber("one hundred and twenty five rupees")).toBe(125);
    expect(parseSpokenNumber("nine hundred ninety nine")).toBe(999);
    // English "do" is a verb, not Hindi 2
    expect(parseSpokenNumber("I do not know")).toBeNull();
    expect(parseSpokenNumber("what to do")).toBeNull();
  });

  it("parses Hindi Devanagari and romanized Hindi", () => {
    expect(parseSpokenNumber("चार दिन")).toBe(4);
    expect(parseSpokenNumber("एक सौ बीस रुपये")).toBe(120);
    expect(parseSpokenNumber("शून्य")).toBe(0);
    expect(parseSpokenNumber("पच्चीस")).toBe(25);
    expect(parseSpokenNumber("char din")).toBe(4);
    expect(parseSpokenNumber("do din")).toBe(2);
    expect(parseSpokenNumber("ek sau bees")).toBe(120);
    expect(parseSpokenNumber("paanch")).toBe(5);
  });

  it("parses Marathi, Bengali, Tamil, Telugu, and Gujarati", () => {
    expect(parseSpokenNumber("दोन दिवस")).toBe(2);
    expect(parseSpokenNumber("दोनशे पन्नास")).toBe(250);
    expect(parseSpokenNumber("চার দিন")).toBe(4);
    expect(parseSpokenNumber("একশো বিশ")).toBe(120);
    expect(parseSpokenNumber("நான்கு நாட்கள்")).toBe(4);
    expect(parseSpokenNumber("இருபத்தி நான்கு")).toBe(24);
    expect(parseSpokenNumber("నాలుగు రోజులు")).toBe(4);
    expect(parseSpokenNumber("రెండు వందల ఇరవై")).toBe(220);
    expect(parseSpokenNumber("ચાર દિવસ")).toBe(4);
    expect(parseSpokenNumber("બસો પચાસ")).toBe(250);
  });

  it("returns null for ambiguous phrases or multiple numbers", () => {
    expect(parseSpokenNumber("do teen din")).toBeNull();
    expect(parseSpokenNumber("two or three days")).toBeNull();
    expect(parseSpokenNumber("four five")).toBeNull();
    expect(parseSpokenNumber("twenty thirty")).toBeNull();
    expect(parseSpokenNumber("five days or ten days")).toBeNull();
    expect(parseSpokenNumber("zero five")).toBeNull();
    expect(parseSpokenNumber("two and three")).toBeNull();
    expect(parseSpokenNumber("")).toBeNull();
    expect(parseSpokenNumber("few days")).toBeNull();
    expect(parseSpokenNumber("one thousand rupees")).toBeNull();
    expect(parseSpokenNumber("one month")).toBeNull();
    expect(parseSpokenNumber("साढ़े चार दिन")).toBeNull();
    expect(parseSpokenNumber("दो हजार रुपये")).toBeNull();
  });
});
