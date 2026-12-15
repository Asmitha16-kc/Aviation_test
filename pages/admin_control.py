import re

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import expect

from pages.base_page import BasePage
from utils.config import BASE_URL


class AdminControlPage(BasePage):
    def __init__(self, page):
        super().__init__(page)

    def open(self):
        if re.search(r"/admin/access-control/?$", self.page.url):
            expect(self.page.get_by_role("tab", name=re.compile(r"Roles & permissions", re.I))).to_be_visible()
            return
        self.page.goto(f"{BASE_URL}/admin/access-control")
        self.page.wait_for_load_state("networkidle")
        expect(self.page).to_have_url(re.compile(r"/admin/access-control(?:[/?#].*)?$"))
        expect(self.page.get_by_role("tab", name=re.compile(r"Roles & permissions", re.I))).to_be_visible()

    def open_organizations(self):
        if re.search(r"/admin/organizations/?$", self.page.url):
            expect(self.page.get_by_role("heading", name="Organizations", exact=True)).to_be_visible()
            return
        self.page.goto(f"{BASE_URL}/admin/organizations")
        expect(self.page.get_by_role("heading", name="Organizations", exact=True)).to_be_visible()

    def open_roles_tab(self):
        tab = self.page.get_by_role("tab", name=re.compile(r"Roles & permissions", re.I))
        expect(tab).to_be_visible()
        tab.click()
        expect(tab).to_have_attribute("aria-selected", "true")

    def open_categories_tab(self):
        tab = self.page.get_by_role("tab", name=re.compile(r"Customer categories", re.I))
        expect(tab).to_be_visible()
        tab.click()
        expect(tab).to_have_attribute("aria-selected", "true")
        try:
            expect(self.checkbox("Fuel Requests for Scheduled")).to_be_visible(timeout=10000)
        except PlaywrightTimeoutError:
            categories_load_error = self.page.get_by_role("alert").filter(
                has_text=re.compile(r"Could not load customer categories", re.I)
            )
            if not categories_load_error.is_visible():
                raise

            self.open_roles_tab()
            tab = self.page.get_by_role("tab", name=re.compile(r"Customer categories", re.I))
            tab.click()
            expect(tab).to_have_attribute("aria-selected", "true")
            expect(self.checkbox("Fuel Requests for Scheduled")).to_be_visible(timeout=10000)

    def open_feedback_categories_tab(self):
        tab = self.page.get_by_role("tab", name=re.compile(r"Feedback categories", re.I))
        expect(tab).to_be_visible()
        tab.click()
        expect(tab).to_have_attribute("aria-selected", "true")

    def organization_actions(self, organization):
        return self.page.get_by_role("button", name=f"Actions for {organization}")

    def edit_organization_category(self, organization, category):
        self.organization_actions(organization).click()
        self.page.get_by_role("menuitem", name="Edit organization").click()
        selector = self.page.get_by_role("combobox").first
        selector.click()
        self.page.get_by_role("option", name=category, exact=True).click()
        self.page.get_by_role("button", name=re.compile(r"^Save changes$", re.I)).click()

    def set_organization_category(self, organization, category):
        self.open_organizations()
        self.organization_actions(organization).click()
        self.page.get_by_role("menuitem", name="Edit organization").click()

        selector = self.page.get_by_role("combobox").first
        current_category = selector.inner_text().strip()
        if current_category == category:
            self.page.keyboard.press("Escape")
            return current_category

        selector.click()
        self.page.get_by_role("option", name=category, exact=True).click()
        self.page.get_by_role("button", name=re.compile(r"^Save changes$", re.I)).click()
        expect(self.organization_row(organization)).to_be_visible()
        return category

    def organization_row(self, organization):
        return self.page.get_by_role("row").filter(has_text=organization).first

    def role_button(self, name):
        return self.page.get_by_role("button", name=re.compile(rf"^{re.escape(name)}(?:\s|$)"))

    def role_actions(self, name):
        return self.page.get_by_role("button", name=f"Actions for {name}")

    def checkbox(self, name):
        return self.page.get_by_role("checkbox", name=name, exact=True)

    def scroll_role_permissions_to_bottom(self, role_name):
        role_heading = self.page.get_by_role("heading", name=role_name, exact=True)
        expect(role_heading).to_be_visible()
        scrolled = role_heading.evaluate(
            """heading => {
                let panel = heading.parentElement;
                while (panel && panel !== document.body && !panel.querySelector("table")) {
                    panel = panel.parentElement;
                }
                if (!panel || panel === document.body) {
                    return false;
                }

                const table = panel.querySelector("table");
                for (let element = table.parentElement;
                     element && element !== document.body;
                     element = element.parentElement) {
                    const style = window.getComputedStyle(element);
                    if (/(auto|scroll)/.test(style.overflowY)
                        && element.scrollHeight > element.clientHeight) {
                        element.scrollTop = element.scrollHeight;
                        return true;
                    }
                    if (element === panel) {
                        break;
                    }
                }
                table.scrollIntoView({ block: "end" });
                return true;
            }"""
        )
        assert scrolled, f"Could not find the {role_name} permissions table."

    def save_changes(self):
        button = self.page.get_by_role("button", name=re.compile(r"^Save changes$", re.I))
        expect(button).to_be_enabled()
        button.click()
        remove_confirmation = self.page.get_by_role("button", name="Remove and save", exact=True)
        try:
            remove_confirmation.wait_for(state="visible", timeout=1500)
        except PlaywrightTimeoutError:
            pass
        else:
            remove_confirmation.click()
        expect(button).to_be_disabled()

    def set_checkbox_and_restore(self, name, desired, tab="roles"):
        checkbox = self.checkbox(name)
        expect(checkbox).to_be_visible()
        original = checkbox.is_checked()
        try:
            if original == desired:
                checkbox.set_checked(not desired)
                self.save_changes()
                checkbox = self.checkbox(name)
                if desired:
                    expect(checkbox).not_to_be_checked()
                else:
                    expect(checkbox).to_be_checked()

            checkbox = self.checkbox(name)
            checkbox.set_checked(desired)
            self.save_changes()
            checkbox = self.checkbox(name)
            if desired:
                expect(checkbox).to_be_checked()
            else:
                expect(checkbox).not_to_be_checked()
        finally:
            checkbox = self.checkbox(name)
            if checkbox.count() == 0:
                if tab == "categories":
                    self.open_categories_tab()
                else:
                    self.open_roles_tab()
                checkbox = self.checkbox(name)
            if checkbox.is_checked() != original:
                checkbox.set_checked(original)
                self.save_changes()

    def add_temporary_role(self, role_name):
        new_role = self.page.get_by_role("button", name="New role")
        if new_role.count() == 0:
            self.open_roles_tab()
            internal = self.page.get_by_role("button", name=re.compile(r"^Internal", re.I))
            if internal.count():
                internal.first.click()
            new_role = self.page.get_by_role("button", name="New role")
        expect(new_role).to_be_visible()
        new_role.click()
        self.page.get_by_role("textbox", name="Role name").fill(role_name)
        self.page.get_by_role("button", name="Add role").click()
        expect(self.role_actions(role_name)).to_be_visible()

    def lock_role(self, role_name):
        self.role_actions(role_name).click()
        self.page.get_by_role("menuitem", name=re.compile(r"^Lock Protect", re.I)).click()

    def unlock_role(self, role_name):
        self.role_actions(role_name).click()
        self.page.get_by_role("menuitem", name="Unlock", exact=True).click()

    def delete_temporary_role(self, role_name):
        self.role_actions(role_name).click()
        self.page.get_by_role("menuitem", name="Delete").click()
        self.page.get_by_role("button", name="Delete role").click()
        expect(self.role_actions(role_name)).to_have_count(0)

    def add_feedback_subcategory(self, category_name, subcategory_name):
        self.page.get_by_role("button", name=f"Open {category_name}").click()
        self.page.get_by_role("button", name="Add subcategory").click()
        dialog = self.page.get_by_role("dialog")
        dialog.get_by_role("textbox", name="Name").fill(subcategory_name)
        dialog.get_by_role("button", name="Add subcategory").click()
        expect(self.page.get_by_text(subcategory_name, exact=True)).to_be_visible()

    def delete_feedback_subcategory(self, subcategory_name):
        actions = self.page.get_by_role("button", name=f"Actions for {subcategory_name}")
        actions.click()
        unlock = self.page.get_by_role("menuitem", name="Unlock", exact=True)
        if unlock.count():
            unlock.click()
            actions.click()
        self.page.get_by_role("menuitem", name="Delete").click()
        self.page.get_by_role("button", name="Delete").click()
        expect(actions).to_have_count(0)

    def add_feedback_category(self, name):
        self.page.get_by_role("button", name="Add category").click()
        dialog = self.page.get_by_role("dialog")
        dialog.get_by_role("textbox", name="Name").fill(name)
        dialog.get_by_role("button", name="Add category").click()
        expect(self.page.get_by_role("button", name=f"Actions for {name}")).to_be_visible()

    def delete_feedback_category(self, name):
        self.page.get_by_role("button", name=f"Actions for {name}").click()
        self.page.get_by_role("menuitem", name="Delete").click()
        self.page.get_by_role("button", name="Delete").click()
        expect(self.page.get_by_role("button", name=f"Actions for {name}")).to_have_count(0)

    def download_organizations_pdf(self):
        self.page.get_by_role("button", name="Download").click()
        with self.page.expect_download() as download_info:
            self.page.get_by_role("menuitem", name="Download as PDF").click()
        return download_info.value
