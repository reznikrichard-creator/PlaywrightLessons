from playwright.sync_api import Page
import pytest

from pages.LoginPage import LoginPage
from pages.InventoryPage import InventoryPage


def test_login_credentials(login_page: LoginPage):
    assert "standard_user" in login_page.get_login_credentials().inner_html()
    assert "secret_sauce" in login_page.get_login_password().inner_html()


def test_standard_user_login(login_page: LoginPage, page: Page):
    # LoginPage only handles login-related locators and methods
    login_page.login_standard_user()

    # InventoryPage handles inventory-related locators and methods
    inventory_page = InventoryPage(page)

    assert inventory_page.get_title().text_content() == "Products"


@pytest.mark.parametrize(
    "username",
    [
        "standard_user",
        "problem_user",
        "visual_user",
    ],
)
def test_login_successful(login_page: LoginPage, username):
    inventory_page = login_page.login_user(username, "secret_sauce")

    assert inventory_page.get_title().text_content() == "Products"


@pytest.mark.parametrize(
    "username, password, error",
    [
        (
            "locked_out_user",
            "secret_sauce",
            "Epic sadface: Sorry, this user has been locked out.",
        ),
        (
            "standard_user",
            "wrong_password",
            "Epic sadface: Username and password do not match any user in this service",
        ),
        (
            "not_a_user",
            "secret_sauce",
            "Epic sadface: Username and password do not match any user in this service",
        ),
        (
            "",
            "secret_sauce",
            "Epic sadface: Username is required",
        ),
        (
            "standard_user",
            "",
            "Epic sadface: Password is required",
        ),
        (
            "",
            "",
            "Epic sadface: Username is required",
        ),
    ],
)
def test_login_fails(login_page: LoginPage, username, password, error):
    login_page.login_user(username, password)

    error_message = login_page.get_error_message()
    error_message.wait_for(state="visible")

    assert error_message.text_content() == error