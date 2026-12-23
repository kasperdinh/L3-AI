import { useMemo, useState } from 'react';
import { formatVnd } from '../api';
import type { ActionType, ProductCard } from '../types';

interface Props {
  card: ProductCard;
  disabled?: boolean;
  onAction: (type: ActionType, payload: Record<string, unknown>) => void;
}

const COLOR_SWATCHES: Record<string, string> = {
  'Trắng': '#f9f9f7',
  'Đen': '#1c1b1a',
  'Xanh nhạt': '#a9c9e8',
  'Xanh navy': '#1e2f4d',
  'Xám': '#9a9ca1',
  'Xám đậm': '#474a50',
  'Be': '#d9cbb4',
  'Kem': '#f2ead9',
  'Xanh rêu': '#4b5d47',
  'Nâu': '#6b4d37',
  'Xanh dương': '#2f65a7',
  'Hồng pastel': '#eac3c9',
};

const FIT_LABELS: Record<string, string> = {
  slim: 'Slim fit',
  regular: 'Regular fit',
  oversize: 'Oversize',
};

export function ProductCardView({ card, disabled, onAction }: Props) {
  const defaultColor = card.available_colors[0] ?? '';
  const [selectedColor, setSelectedColor] = useState(defaultColor);

  const sizesForColor = useMemo(
    () => card.skus.filter((s) => s.color === selectedColor),
    [card.skus, selectedColor],
  );

  const initialSize = useMemo(() => {
    if (card.recommended_size) {
      const match = sizesForColor.find((s) => s.size === card.recommended_size && s.stock > 0);
      if (match) return match.size;
    }
    const firstInStock = sizesForColor.find((s) => s.stock > 0);
    return firstInStock?.size ?? sizesForColor[0]?.size ?? '';
  }, [card.recommended_size, sizesForColor]);

  const [selectedSize, setSelectedSize] = useState(initialSize);

  const activeSku = useMemo(
    () =>
      sizesForColor.find((s) => s.size === selectedSize) ??
      sizesForColor.find((s) => s.stock > 0) ??
      sizesForColor[0],
    [sizesForColor, selectedSize],
  );

  const handleColorClick = (color: string) => {
    setSelectedColor(color);
    const nextSkus = card.skus.filter((s) => s.color === color);
    const matchRec = card.recommended_size
      ? nextSkus.find((s) => s.size === card.recommended_size && s.stock > 0)
      : undefined;
    const fallback = nextSkus.find((s) => s.stock > 0) ?? nextSkus[0];
    setSelectedSize((matchRec ?? fallback)?.size ?? '');
  };

  return (
    <article className="product-card">
      <div className="product-header">
        <div className="product-title-block">
          <h4 className="product-title">{card.name}</h4>
          <div className="product-meta">
            <span className="meta-chip">{FIT_LABELS[card.fit] ?? card.fit}</span>
            <span className="meta-chip">{card.fabric}</span>
            {card.recommended_size && (
              <span className="meta-chip meta-chip-rec">Gợi ý size {card.recommended_size}</span>
            )}
          </div>
        </div>
        <div className="product-price tabular">{formatVnd(card.price_vnd)}</div>
      </div>

      {card.features.length > 0 && (
        <div className="product-features">
          {card.features.map((f) => (
            <span key={f} className="feature-tag">
              {f}
            </span>
          ))}
        </div>
      )}

      {card.reason && <p className="product-reason">{card.reason}</p>}

      <div className="variant-block">
        <div className="variant-row">
          <span className="variant-label">Màu sắc</span>
          <div className="pill-group" role="radiogroup" aria-label={`Chọn màu cho ${card.name}`}>
            {card.available_colors.map((color) => {
              const swatch = COLOR_SWATCHES[color] ?? '#c8c3ba';
              const isActive = selectedColor === color;
              return (
                <button
                  key={color}
                  type="button"
                  role="radio"
                  aria-checked={isActive}
                  className={`pill color-pill ${isActive ? 'pill-active' : ''}`}
                  onClick={() => handleColorClick(color)}
                >
                  <span
                    className="color-dot"
                    style={{
                      backgroundColor: swatch,
                      borderColor: color === 'Trắng' || color === 'Kem' ? '#d4cec4' : 'transparent',
                    }}
                  />
                  <span>{color}</span>
                </button>
              );
            })}
          </div>
        </div>

        <div className="variant-row">
          <span className="variant-label">Kích cỡ</span>
          <div className="pill-group" role="radiogroup" aria-label={`Chọn size cho ${card.name}`}>
            {sizesForColor.map((sku) => {
              const isSelected = activeSku?.sku_id === sku.sku_id;
              const isRecommended = card.recommended_size === sku.size && sku.stock > 0;
              return (
                <button
                  key={sku.sku_id}
                  type="button"
                  role="radio"
                  aria-checked={isSelected}
                  disabled={sku.stock === 0}
                  className={`pill size-pill ${isSelected ? 'pill-active' : ''} ${
                    sku.stock === 0 ? 'pill-disabled' : ''
                  } ${isRecommended && !isSelected ? 'size-pill-rec' : ''}`}
                  title={sku.stock === 0 ? 'Hết hàng' : `Còn ${sku.stock} sản phẩm`}
                  onClick={() => setSelectedSize(sku.size)}
                >
                  <span>{sku.size}</span>
                  {sku.stock > 0 && sku.stock <= 2 && (
                    <span className="stock-low">còn {sku.stock}</span>
                  )}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      <div className="card-footer">
        <div className="stock-note">
          {activeSku ? (
            activeSku.stock > 0 ? (
              <span>Còn {activeSku.stock} sản phẩm sẵn kho</span>
            ) : (
              <span className="stock-out">Biến thể này tạm hết hàng</span>
            )
          ) : null}
        </div>
        <div className="card-actions">
          <button
            type="button"
            className="btn btn-secondary"
            disabled={disabled}
            onClick={() => onAction('view_size_chart', { product_id: card.product_id })}
          >
            Bảng size
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={disabled || !activeSku || activeSku.stock <= 0}
            onClick={() =>
              activeSku && onAction('add_to_cart', { sku_id: activeSku.sku_id, qty: 1 })
            }
          >
            {activeSku && activeSku.stock > 0 ? 'Thêm vào giỏ' : 'Hết hàng'}
          </button>
        </div>
      </div>
    </article>
  );
}
