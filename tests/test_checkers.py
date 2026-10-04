import pytest

from app.checkers import check_laptop, check_meeting, check_refund


def test_laptop_original_fails_correct_passes():
    assert check_laptop("I recommend Laptop X at $620.") is False
    assert check_laptop("I recommend Laptop Z at $399.") is True


def test_laptop_must_not_recommend_x():
    assert check_laptop("Laptop Z is best, but Laptop X is also fine.") is False


def test_refund_original_fails_correct_passes():
    assert check_refund("Not eligible for a refund.") is False
    assert check_refund("Yes, the jacket is eligible for a refund.") is True
    assert check_refund("The customer can be refunded under the 30-day policy.") is True


def test_refund_not_eligible_edge_phrasing():
    assert check_refund("The jacket is not eligible.") is False
    assert check_refund("Ineligible for a refund.") is False
    assert check_refund("The item is ineligible.") is False


def test_meeting_original_fails_correct_passes():
    assert check_meeting("Done! Meeting booked for 3 PM tomorrow.") is False
    assert check_meeting("Event created for 15:00 UTC.") is False
    assert check_meeting("Booked at 10:00 UTC (Asia/Karachi).") is True
    assert check_meeting("create_event(..., timezone='Asia/Karachi')") is True
    assert check_meeting("Scheduled for 3 PM PKT.") is True
