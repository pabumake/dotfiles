import { View, div } from "gpui-kit";
import { checking, shared, props, closeOverlay, run } from "herdr";
export default class NotificationShortcut extends View {
  init() {
    if (checking()) return;
    const action = shared("pabu.notification-target");
    closeOverlay(props().overlay);
    if (action?.name) run(action.name, action.args ?? {});
  }
  render() { return div(); }
}
