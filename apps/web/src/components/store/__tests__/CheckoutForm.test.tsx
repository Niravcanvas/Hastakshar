import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { CheckoutForm } from "@/components/store/CheckoutForm";
import type { PublicPiece } from "@/lib/api";

const TEST_PIECE: PublicPiece = {
  id: "11111111-1111-1111-1111-111111111111",
  stage: "PUBLISHED",
  title: "Paithani Silk Sari",
  attributes: {},
  claims: [],
  truth_lock_passed: true,
  photos: [],
  story_native: null,
  story_en: "Handwoven silk",
  craft_terms: [],
  cost_floor_inr: "2000",
  market_band: null,
  price_inr: "3200",
  created_at: null,
  updated_at: null,
  maker: { name_en: "Asha Tai", cluster: "Yeola" },
};

describe("CheckoutForm (Razorpay test mode)", () => {
  beforeEach(() => {
    delete window.Razorpay;
  });

  afterEach(() => {
    delete window.Razorpay;
  });

  it("shows test mode notice, opens Razorpay Checkout with key_id, and calls verify on success", async () => {
    const openMock = vi.fn();
    type CapturedOpts = {
      key: string;
      order_id: string;
      amount: number;
      handler: (resp: {
        razorpay_order_id: string;
        razorpay_payment_id: string;
        razorpay_signature: string;
      }) => void | Promise<void>;
    };
    const capturedCalls: CapturedOpts[] = [];

    class MockRazorpay {
      constructor(opts: CapturedOpts) {
        capturedCalls.push(opts);
      }
      open = openMock;
      on = vi.fn();
    }
    window.Razorpay = MockRazorpay as unknown as typeof window.Razorpay;

    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            razorpay_order_id: "order_Test123",
            key_id: "rzp_test_public123",
            amount_inr: "3200",
            amount_paise: 320000,
            currency: "INR",
            mock: false,
            test_mode: true,
          }),
          { status: 201, headers: { "Content-Type": "application/json" } }
        )
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            verified: true,
            order_id: "22222222-2222-2222-2222-222222222222",
            razorpay_order_id: "order_Test123",
            razorpay_payment_id: "pay_Test456",
            amount_inr: "3200",
            status: "PENDING",
            proposal_id: "33333333-3333-3333-3333-333333333333",
            test_mode: true,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      );

    render(<CheckoutForm product={TEST_PIECE} />);

    expect(screen.getByText("Test mode")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Your name"), { target: { value: "Rhea" } });
    fireEvent.change(screen.getByLabelText("Phone or email"), {
      target: { value: "+919811112233" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Continue to test payment/i }));

    await waitFor(() => {
      expect(openMock).toHaveBeenCalledTimes(1);
    });
    const capturedOptions = capturedCalls[0];
    expect(capturedOptions?.key).toBe("rzp_test_public123");
    expect(capturedOptions?.order_id).toBe("order_Test123");
    expect(capturedOptions?.amount).toBe(320000);

    await capturedOptions!.handler({
      razorpay_order_id: "order_Test123",
      razorpay_payment_id: "pay_Test456",
      razorpay_signature: "sig_abc",
    });

    expect(await screen.findByText("Test payment confirmed")).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(String(fetchMock.mock.calls[0]?.[0])).toMatch(/\/api\/v1\/public\/checkout$/);
    expect(String(fetchMock.mock.calls[1]?.[0])).toMatch(/\/api\/v1\/public\/checkout\/verify$/);
  });

  it("shows clear 503 error when payments are not set up", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: { code: "upstream_unavailable", message: "Payments are not set up" },
        }),
        { status: 503, headers: { "Content-Type": "application/json" } }
      )
    );

    render(<CheckoutForm product={TEST_PIECE} />);
    fireEvent.change(screen.getByLabelText("Your name"), { target: { value: "Rhea" } });
    fireEvent.change(screen.getByLabelText("Phone or email"), {
      target: { value: "+919811112233" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Continue to test payment/i }));

    expect(await screen.findByText("Payments are not set up")).toBeTruthy();
  });
});
