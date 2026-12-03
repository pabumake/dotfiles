import { View, div } from "gpui-kit";
import { checking, focused, panes, props, closeOverlay, run } from "herdr";
export default class CyclePane extends View {
  init() {
    if (checking()) return;
    const f = focused();
    const list = panes().filter(p => p.tab === f?.tab);
    const index = list.findIndex(p => p.pane === f?.pane);
    closeOverlay(props().overlay);
    if (list.length) run("pane.focus", { pane: list[(index + -1 + list.length) % list.length].pane });
  }
  render() { return div(); }
}
