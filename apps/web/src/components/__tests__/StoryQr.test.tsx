import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { StoryQr } from "@/components/StoryQr";

describe("StoryQr", () => {
  it("draws a QR code whose content depends on the piece", () => {
    const first = render(<StoryQr pieceId="piece-one" label="Story QR" />);
    const one = screen.getByRole("img", { name: "Story QR" }).innerHTML;
    first.unmount();
    render(<StoryQr pieceId="piece-two" label="Story QR" />);
    const two = screen.getByRole("img", { name: "Story QR" }).innerHTML;
    expect(one).toContain("<path");
    expect(two).not.toBe(one);
  });
});
