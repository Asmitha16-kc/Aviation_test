import re
from uuid import uuid4

import pytest
from playwright.sync_api import expect

from pages.admin_control import AdminControlPage


pytestmark = pytest.mark.slow

ORGANIZATION = "SNV AVIATION PRIVATE LTD"


@pytest.fixture(scope="module")
def admin_control(_super_admin_session):
    page = AdminControlPage(_super_admin_session)

    page.set_organization_category(ORGANIZATION, "Scheduled")
    page.open()
    page.open_categories_tab()
    fuel_requests = page.checkbox("Fuel Requests for Scheduled")
    if not fuel_requests.is_checked():
        fuel_requests.check()
        page.save_changes()
    page.open_roles_tab()
    yield page

    page.set_organization_category(ORGANIZATION, "Non-Scheduled")
    download = page.download_organizations_pdf()
    assert download.failure() is None
    assert download.suggested_filename.lower().endswith(".pdf")


def test_admin_control_tabs_and_category_sections_are_accessible(admin_control):
    admin_control.open_roles_tab()
    admin_control.open_categories_tab()
    expect(admin_control.page.get_by_role("checkbox", name="Fuel Requests for Scheduled")).to_be_visible()

    admin_control.open_feedback_categories_tab()
    expect(admin_control.page.get_by_role("button", name="Add category")).to_be_visible()


def test_scheduled_role_is_expanded_and_permission_can_be_changed_and_restored(admin_control):
    admin_control.open_roles_tab()
    customer_admin_role = admin_control.role_button("Customer Administrator")
    expect(customer_admin_role).to_be_visible()
    customer_admin_role.click()
    admin_control.set_checkbox_and_restore("View access for Fuel Requests", False, tab="roles")


def test_dashboard_permission_can_be_changed_and_restored(admin_control):
    admin_control.open_roles_tab()
    customer_admin_role = admin_control.role_button("Customer Administrator")
    expect(customer_admin_role).to_be_visible()
    customer_admin_role.click()
    admin_control.set_checkbox_and_restore("Delivery KPIs for Dashboard", False, tab="roles")


def test_fuel_request_emails_for_role_can_be_enabled_and_disabled(admin_control):
    admin_control.open_roles_tab()
    customer_admin_role = admin_control.role_button("Customer Administrator")
    expect(customer_admin_role).to_be_visible()
    customer_admin_role.click()

    email_checkbox = admin_control.page.get_by_role(
        "checkbox", name=re.compile(r"Fuel request emails to holders of this role", re.IGNORECASE)
    )
    expect(email_checkbox).to_be_visible()
    expect(email_checkbox).to_be_enabled()
    initial_state = email_checkbox.is_checked()
    email_checkbox.locator("xpath=..").click()
    if initial_state:
        expect(email_checkbox).not_to_be_checked()
    else:
        expect(email_checkbox).to_be_checked()
    email_checkbox.locator("xpath=..").click()
    if initial_state:
        expect(email_checkbox).to_be_checked()
    else:
        expect(email_checkbox).not_to_be_checked()


def test_scheduled_fuel_request_category_controls_role_permission(admin_control):
    admin_control.open_categories_tab()
    fuel_requests = admin_control.checkbox("Fuel Requests for Scheduled")
    expect(fuel_requests).to_be_visible()
    if not fuel_requests.is_checked():
        fuel_requests.check()
        admin_control.save_changes()

    fuel_requests = admin_control.checkbox("Fuel Requests for Scheduled")
    fuel_requests.uncheck()
    admin_control.save_changes()
    expect(admin_control.checkbox("Fuel Requests for Scheduled")).not_to_be_checked()

    admin_control.open_roles_tab()
    admin_control.role_button("Customer Administrator").click()
    admin_control.scroll_role_permissions_to_bottom("Customer Administrator")
    fuel_request_permission = admin_control.checkbox("View access for Fuel Requests")
    expect(
        admin_control.page.get_by_role("alert").filter(
            has_text=re.compile(r"Scheduled.*does not include Fuel Requests", re.IGNORECASE)
        )
    ).to_be_visible(timeout=10000)
    expect(fuel_request_permission).to_have_count(0, timeout=10000)

    admin_control.open_categories_tab()
    admin_control.checkbox("Fuel Requests for Scheduled").check()
    admin_control.save_changes()
    expect(admin_control.checkbox("Fuel Requests for Scheduled")).to_be_checked()

    admin_control.open_roles_tab()
    admin_control.role_button("Customer Administrator").click()
    fuel_request_permission = admin_control.checkbox("View access for Fuel Requests")
    expect(fuel_request_permission).to_be_visible(timeout=10000)
    fuel_request_permission.scroll_into_view_if_needed()
    expect(fuel_request_permission).to_be_visible(timeout=10000)


def test_temporary_internal_role_can_be_added_locked_unlocked_and_deleted(admin_control):
    admin_control.open_roles_tab()

    role_name = f"Management user {uuid4().hex[:8]}"
    admin_control.add_temporary_role(role_name)
    admin_control.lock_role(role_name)
    admin_control.unlock_role(role_name)
    admin_control.delete_temporary_role(role_name)


def test_temporary_feedback_category_and_subcategory_can_be_added_and_deleted(admin_control):
    admin_control.open_feedback_categories_tab()

    subcategory_name = f"Category {uuid4().hex[:8]}"
    admin_control.add_feedback_subcategory("Customer enquiry", subcategory_name)
    admin_control.delete_feedback_subcategory(subcategory_name)

    category_name = f"Service management {uuid4().hex[:8]}"
    admin_control.add_feedback_category(category_name)
    admin_control.delete_feedback_category(category_name)
