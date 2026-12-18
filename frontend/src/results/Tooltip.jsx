import { useEffect, useLayoutEffect, useRef, useState } from "react";

/* Одна подсказка на всю панель: при движении мыши перерисовывается только она. */
let publish = () => {};
export const hideTip = () => publish(null);

export const tipProps = (text) => ({
  tabIndex: 0,
  onPointerMove: (e) => publish({ text, x: e.clientX, y: e.clientY }),
  onPointerLeave: hideTip,
  onFocus: (e) => {
    const box = e.currentTarget.getBoundingClientRect();
    publish({ text, x: box.left, y: box.top });
  },
  onBlur: hideTip,
});

export default function Tooltip() {
  const [tip, setTip] = useState(null);
  const node = useRef(null);
  useEffect(() => {
    publish = setTip;
    return () => { publish = () => {}; };
  }, []);
  useLayoutEffect(() => {
    if (!tip) return;
    const box = node.current;
    box.style.left = Math.min(tip.x + 14, window.innerWidth - box.offsetWidth - 8) + "px";
    box.style.top = Math.max(8, tip.y - box.offsetHeight - 12) + "px";
  }, [tip]);
  return tip && <div className="tooltip" role="status" ref={node}>{tip.text}</div>;
}
