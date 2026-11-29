import secrets
import string

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db

_CODE_ALPHABET = string.ascii_uppercase + string.digits


def generate_invite_code(length=8):
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))


# Many-to-many link tables (no extra columns, so plain tables are enough)
user_restrictions = db.Table(
    "user_restrictions",
    db.Column("user_id", db.Integer, db.ForeignKey("users.id"), primary_key=True),
    db.Column(
        "restriction_id",
        db.Integer,
        db.ForeignKey("dietary_restrictions.id"),
        primary_key=True,
    ),
)

ingredient_flags = db.Table(
    "ingredient_flags",
    db.Column(
        "ingredient_id", db.Integer, db.ForeignKey("ingredients.id"), primary_key=True
    ),
    db.Column(
        "restriction_id",
        db.Integer,
        db.ForeignKey("dietary_restrictions.id"),
        primary_key=True,
    ),
)


class Household(db.Model):
    __tablename__ = "households"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    invite_code = db.Column(
        db.String(12), unique=True, nullable=False, default=generate_invite_code
    )

    users = db.relationship("User", back_populates="household")
    recipes = db.relationship(
        "Recipe", back_populates="household", cascade="all, delete-orphan"
    )
    meal_plan_entries = db.relationship(
        "MealPlanEntry", back_populates="household", cascade="all, delete-orphan"
    )
    shopping_items = db.relationship(
        "ShoppingItem", back_populates="household", cascade="all, delete-orphan"
    )


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    household_id = db.Column(db.Integer, db.ForeignKey("households.id"), nullable=True)

    household = db.relationship("Household", back_populates="users")
    restrictions = db.relationship(
        "DietaryRestriction", secondary=user_restrictions, back_populates="users"
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password, method="pbkdf2:sha256")

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class DietaryRestriction(db.Model):
    __tablename__ = "dietary_restrictions"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)

    users = db.relationship(
        "User", secondary=user_restrictions, back_populates="restrictions"
    )
    flagged_ingredients = db.relationship(
        "Ingredient", secondary=ingredient_flags, back_populates="flags"
    )


class Ingredient(db.Model):
    __tablename__ = "ingredients"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)

    # Restrictions this ingredient violates (for example chicken -> vegetarian)
    flags = db.relationship(
        "DietaryRestriction",
        secondary=ingredient_flags,
        back_populates="flagged_ingredients",
    )
    recipe_links = db.relationship("RecipeIngredient", back_populates="ingredient")


class Recipe(db.Model):
    __tablename__ = "recipes"

    id = db.Column(db.Integer, primary_key=True)
    household_id = db.Column(
        db.Integer, db.ForeignKey("households.id"), nullable=False
    )
    name = db.Column(db.String(150), nullable=False)
    instructions = db.Column(db.Text, nullable=False, default="")
    servings = db.Column(db.Integer, nullable=False, default=1)

    household = db.relationship("Household", back_populates="recipes")
    ingredient_links = db.relationship(
        "RecipeIngredient", back_populates="recipe", cascade="all, delete-orphan"
    )


class RecipeIngredient(db.Model):
    """Join table between recipes and ingredients, with an amount and unit."""

    __tablename__ = "recipe_ingredients"

    recipe_id = db.Column(db.Integer, db.ForeignKey("recipes.id"), primary_key=True)
    ingredient_id = db.Column(
        db.Integer, db.ForeignKey("ingredients.id"), primary_key=True
    )
    quantity = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(20), nullable=False, default="")

    recipe = db.relationship("Recipe", back_populates="ingredient_links")
    ingredient = db.relationship("Ingredient", back_populates="recipe_links")


class MealPlanEntry(db.Model):
    __tablename__ = "meal_plan_entries"

    id = db.Column(db.Integer, primary_key=True)
    household_id = db.Column(
        db.Integer, db.ForeignKey("households.id"), nullable=False
    )
    recipe_id = db.Column(db.Integer, db.ForeignKey("recipes.id"), nullable=False)
    date = db.Column(db.Date, nullable=False)
    meal_type = db.Column(db.String(20), nullable=False, default="dinner")

    household = db.relationship("Household", back_populates="meal_plan_entries")
    recipe = db.relationship("Recipe")


class ShoppingItem(db.Model):
    __tablename__ = "shopping_items"

    id = db.Column(db.Integer, primary_key=True)
    household_id = db.Column(
        db.Integer, db.ForeignKey("households.id"), nullable=False
    )
    ingredient_id = db.Column(
        db.Integer, db.ForeignKey("ingredients.id"), nullable=False
    )
    quantity = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(20), nullable=False, default="")
    is_checked = db.Column(db.Boolean, nullable=False, default=False)
    week_start = db.Column(db.Date, nullable=False)

    household = db.relationship("Household", back_populates="shopping_items")
    ingredient = db.relationship("Ingredient")
