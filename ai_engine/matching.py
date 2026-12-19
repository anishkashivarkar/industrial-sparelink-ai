from rapidfuzz import fuzz


def calculate_similarity(query, inventory_item):

    query = query.lower()
    inventory_item = inventory_item.lower()

    score = fuzz.token_set_ratio(
        query,
        inventory_item
    )

    return score


def match_spare_parts(query, spare_parts):

    results = []

    for part in spare_parts:

        name_score = calculate_similarity(
            query,
            part.name
        )

        description_score = calculate_similarity(
            query,
            part.description or ""
        )

        final_score = max(
            name_score,
            description_score
        )

        if final_score >= 40:

            results.append({
                "part_id": part.id,
                "part_name": part.name,
                "part_number": part.part_number,
                "supplier": part.supplier.name,
                "location": part.supplier.location,
                "quantity": part.quantity,
                "price": part.price,
                "similarity_score": round(final_score, 2)
            })

    results.sort(
        key=lambda x: x["similarity_score"],
        reverse=True
    )

    return results