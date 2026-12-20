"""check_inventory: find a product and report stock/price from the live database."""
import re

from kadoon_ai.schemas import InventoryRequest, InventoryResult, ProductInfo
from kadoon_ai.tools.db import get_connection

LOW_STOCK_THRESHOLD = 5   # this many units or fewer counts as "low stock"
MIN_MATCH_SCORE = 0.6     # share of the query's words that must appear in the product

# Words that say nothing about WHICH product is meant.
STOPWORDS = {
    "the", "a", "an", "is", "are", "do", "does", "you", "your", "have", "has",
    "in", "stock", "of", "for", "to", "and", "or", "how", "much", "many",
    "price", "cost", "what", "any", "please", "need", "want", "buy", "i", "me",
    "my", "can", "get", "sell", "available", "there", "it", "on", "with",
}


def _tokens(text: str) -> set[str]:
    """Lowercase words, with a trailing plural 's' removed, minus stopwords."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    stemmed = {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words}
    return stemmed - STOPWORDS


def _to_product(row) -> ProductInfo:
    return ProductInfo(
        sku=row["sku"],
        name=row["name"],
        brand=row["brand"],
        category=row["category"],
        price_sar=row["price_sar"],
        stock=row["stock"],
        updated_at=row["updated_at"],
    )


def _find_matches(query: str, products: list[ProductInfo]) -> list[ProductInfo]:
    """Return the best-matching product(s): one normally, several if tied, none if no match."""
    # 1) Exact SKU mentioned in the text (e.g. "AUR-MK-200")
    lowered = query.lower()
    for product in products:
        if product.sku.lower() in lowered:
            return [product]

    # 2) Word overlap: what fraction of the query's words appear in the product?
    query_words = _tokens(query)
    if not query_words:
        return []
    scored: list[tuple[float, ProductInfo]] = []
    for product in products:
        product_words = _tokens(f"{product.name} {product.brand} {product.category}")
        score = len(query_words & product_words) / len(query_words)
        scored.append((score, product))

    best_score = max(score for score, _ in scored)
    if best_score < MIN_MATCH_SCORE:
        return []
    return [product for score, product in scored if abs(score - best_score) < 1e-9]


def check_inventory(request: InventoryRequest) -> InventoryResult:
    """Look up a product and compare its stock with the requested quantity."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT sku, name, brand, category, price_sar, stock, updated_at FROM products"
        ).fetchall()
    products = [_to_product(row) for row in rows]

    matches = _find_matches(request.product, products)

    def result(status, **extra) -> InventoryResult:
        return InventoryResult(
            status=status, query=request.product, requested_qty=request.qty, **extra
        )

    if not matches:
        return result("not_found")
    if len(matches) > 1:
        return result("ambiguous", candidates=matches)

    product = matches[0]
    if product.stock == 0:
        return result("out_of_stock", product=product)
    if product.stock < request.qty:
        return result("insufficient_stock", product=product)
    if product.stock <= LOW_STOCK_THRESHOLD:
        return result("low_stock", product=product)
    return result("in_stock", product=product)