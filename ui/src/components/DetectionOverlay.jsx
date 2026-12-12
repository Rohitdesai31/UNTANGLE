 
import React from "react";

import "../styles/detection-overlay.css";

export default function DetectionOverlay({
  type,
  item,
  x,
  y,
  width,
  height,
  selected = false,
  onClick,
}) {
  const isSymbol = type === "symbol";
  const isNearTop = (Number(y) || 0) < 24;

  const label =
    item?.tag ||
    item?.class_name ||
    item?.text ||
    "Detection";

  const confidence =
    item?.confidence !== undefined &&
    item?.confidence !== null
      ? `${(
          Number(item.confidence) * 100
        ).toFixed(0)}%`
      : null;

  return (
    <div
      className={`ut-detection-overlay ${
        isSymbol
          ? "ut-detection-symbol"
          : "ut-detection-ocr"
      } ${
        selected
          ? "is-selected"
          : ""
      }`}
      style={{
        left: x,
        top: y,
        width,
        height,
      }}
      onClick={(event) => {
        event.stopPropagation();

        if (onClick) {
          onClick();
        }
      }}
      title={`${label}${
        confidence
          ? ` · ${confidence}`
          : ""
      }`}
    >
      <span className="ut-detection-label" style={isNearTop ? { top: "auto", bottom: "-22px" } : undefined}>
        {selected && (
          <b>SELECTED · </b>
        )}

        {label}
      </span>

      {confidence && (
        <span className="ut-detection-confidence">
          {confidence}
        </span>
      )}
    </div>
  );
}

