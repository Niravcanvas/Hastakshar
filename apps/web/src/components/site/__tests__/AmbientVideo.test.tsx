// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AmbientVideo } from "@/components/site/AmbientVideo";

type ObserverCallback = (entries: IntersectionObserverEntry[]) => void;

describe("AmbientVideo", () => {
  let observerCallback: ObserverCallback | null = null;
  let observeSpy: ReturnType<typeof vi.fn>;
  let disconnectSpy: ReturnType<typeof vi.fn>;
  let reducedMotion = false;

  beforeEach(() => {
    observerCallback = null;
    reducedMotion = false;
    observeSpy = vi.fn();
    disconnectSpy = vi.fn();

    class MockIntersectionObserver {
      constructor(cb: ObserverCallback) {
        observerCallback = cb;
      }
      observe = observeSpy;
      unobserve = vi.fn();
      disconnect = disconnectSpy;
    }

    Object.defineProperty(window, "IntersectionObserver", {
      value: MockIntersectionObserver,
      configurable: true,
    });

    Object.defineProperty(window, "matchMedia", {
      value: vi.fn((query: string) => ({
        matches: query === "(prefers-reduced-motion: reduce)" ? reducedMotion : false,
        media: query,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
      configurable: true,
    });
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  function triggerIntersection(isIntersecting: boolean, target: Element) {
    act(() => {
      observerCallback?.([{ isIntersecting, target } as IntersectionObserverEntry]);
    });
  }

  it("shows poster and never calls play() under prefers-reduced-motion: reduce", () => {
    reducedMotion = true;
    const playSpy = vi
      .spyOn(HTMLMediaElement.prototype, "play")
      .mockImplementation(() => Promise.resolve());

    render(
      <AmbientVideo
        src="/videos/weaving-loom.mp4"
        poster="/videos/weaving-loom.jpg"
        ariaLabel="Handloom weaving"
      />
    );

    const video = screen.getByLabelText("Handloom weaving") as HTMLVideoElement;
    expect(video.getAttribute("poster")).toBe("/videos/weaving-loom.jpg");
    expect(video.getAttribute("preload")).toBe("none");
    expect(video.muted).toBe(true);
    expect(video.loop).toBe(true);
    expect(video.playsInline).toBe(true);

    triggerIntersection(true, video);

    expect(playSpy).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Play video" })).toBeTruthy();
  });

  it("toggles between Pause and Play when clicked", async () => {
    const playSpy = vi
      .spyOn(HTMLMediaElement.prototype, "play")
      .mockImplementation(() => Promise.resolve());
    const pauseSpy = vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => {});

    render(
      <AmbientVideo
        src="/videos/weaving-hands.mp4"
        poster="/videos/weaving-hands.jpg"
        ariaLabel="Hands working with threads"
      />
    );

    const video = screen.getByLabelText("Hands working with threads");
    triggerIntersection(true, video);

    await waitFor(() => {
      expect(playSpy).toHaveBeenCalledTimes(1);
      expect(screen.getByRole("button", { name: "Pause video" })).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: "Pause video" }));
    expect(pauseSpy).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Play video" })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Play video" }));
    await waitFor(() => {
      expect(playSpy).toHaveBeenCalledTimes(2);
      expect(screen.getByRole("button", { name: "Pause video" })).toBeTruthy();
    });
  });

  it("keeps user pause when scrolling away and back into view", async () => {
    const playSpy = vi
      .spyOn(HTMLMediaElement.prototype, "play")
      .mockImplementation(() => Promise.resolve());
    vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => {});

    render(
      <AmbientVideo
        src="/videos/weaving-story.mp4"
        poster="/videos/weaving-story.jpg"
        ariaLabel="Handloom in daylight"
      />
    );

    const video = screen.getByLabelText("Handloom in daylight");
    triggerIntersection(true, video);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Pause video" })).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: "Pause video" }));
    expect(screen.getByRole("button", { name: "Play video" })).toBeTruthy();

    triggerIntersection(false, video);
    triggerIntersection(true, video);

    expect(playSpy).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Play video" })).toBeTruthy();
  });

  it("offers Play when play() is rejected", async () => {
    vi.spyOn(HTMLMediaElement.prototype, "play").mockImplementation(() =>
      Promise.reject(new Error("NotAllowedError"))
    );

    render(
      <AmbientVideo
        src="/videos/weaving-loom.mp4"
        poster="/videos/weaving-loom.jpg"
        ariaLabel="Handloom weaving"
      />
    );

    const video = screen.getByLabelText("Handloom weaving");
    triggerIntersection(true, video);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Play video" })).toBeTruthy();
    });
  });
});
