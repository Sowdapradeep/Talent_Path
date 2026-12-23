// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AvatarCropper } from "./AvatarCropper";
import { avatarFileError, AVATAR_INPUT_MAX, CROP_START, ZOOM_MAX } from "@/lib/avatar";

afterEach(cleanup);

function setup(zoom = 2) {
  const img = new Image();
  Object.defineProperties(img, { naturalWidth: { value: 400 }, naturalHeight: { value: 200 } });
  const onChange = vi.fn();
  render(<AvatarCropper img={img} crop={{ zoom, x: 0, y: 0 }} onChange={onChange} />);
  return { frame: screen.getByRole("application"), onChange };
}

it("lets keyboard users move the crop precisely or in larger steps", () => {
  const { frame, onChange } = setup();
  fireEvent.keyDown(frame, { key: "ArrowLeft" });
  expect(onChange).toHaveBeenLastCalledWith({ zoom: 2, x: -0.02, y: 0 });
  fireEvent.keyDown(frame, { key: "ArrowDown", shiftKey: true });
  expect(onChange).toHaveBeenLastCalledWith({ zoom: 2, x: 0, y: 0.1 });
});

it("limits zoom and resets the crop", () => {
  const { onChange } = setup(ZOOM_MAX);
  fireEvent.click(screen.getByRole("button", { name: "Zoom in" }));
  expect(onChange).toHaveBeenLastCalledWith({ ...CROP_START, zoom: ZOOM_MAX });
  fireEvent.click(screen.getByRole("button", { name: "Reset position" }));
  expect(onChange).toHaveBeenLastCalledWith(CROP_START);
});

it("validates format, empty files and the exact upload boundary", () => {
  const file = (size: number, type = "image/png") => new File([new Uint8Array(size)], "avatar.png", { type });
  expect(avatarFileError(file(1, "text/plain"))).toMatch(/PNG/);
  expect(avatarFileError(file(0))).toMatch(/empty/);
  expect(avatarFileError(file(AVATAR_INPUT_MAX))).toBeNull();
  expect(avatarFileError(file(AVATAR_INPUT_MAX + 1))).toMatch(/2 MB/);
});
