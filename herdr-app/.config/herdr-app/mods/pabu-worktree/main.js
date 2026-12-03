import { View, div } from "gpui-kit";
import { checking, focused, props, closeOverlay, openOverlay } from "herdr";
export default class WorktreeShortcut extends View {
  init() {
    if (checking()) return;
    const f = focused();
    closeOverlay(props().overlay);
    if (f?.space) openOverlay({ mod: "worktree", kind: "dialog", width: 460, height: 280,
      props: { space: f.space, folder: f.cwd, action: "new" } });
  }
  render() { return div(); }
}
