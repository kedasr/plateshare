from collections import namedtuple

Conflict = namedtuple("Conflict", ["member", "restriction", "ingredients"])


def find_conflicts(recipe, members):
    """List every member whose dietary restrictions clash with the recipe.

    An ingredient clashes with a restriction when it is flagged for it (for
    example chicken is flagged for vegetarian). Returns one Conflict per
    member and restriction, listing the ingredients involved.
    """
    flagged = {}  # restriction id -> names of this recipe's ingredients flagged for it
    for link in recipe.ingredient_links:
        ingredient = link.ingredient
        for restriction in ingredient.flags:
            flagged.setdefault(restriction.id, set()).add(ingredient.name)

    conflicts = []
    for member in sorted(members, key=lambda m: m.name.lower()):
        for restriction in sorted(member.restrictions, key=lambda r: r.name):
            names = flagged.get(restriction.id)
            if names:
                conflicts.append(
                    Conflict(
                        member=member.name,
                        restriction=restriction.name,
                        ingredients=sorted(names),
                    )
                )
    return conflicts


def summarize_conflicts(conflicts):
    """One line for a flash message, like: Grace (vegetarian: chicken)."""
    return "; ".join(
        "{} ({}: {})".format(c.member, c.restriction, ", ".join(c.ingredients))
        for c in conflicts
    )
