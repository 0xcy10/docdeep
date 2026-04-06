from app.services.ioc_service import extract_iocs


def test_extract_iocs_basic():
    text = "Contact test@example.com and fetch https://evil.example/payload from 8.8.8.8 using powershell"
    iocs = extract_iocs(text)
    assert "test@example.com" in iocs["emails"]
    assert any(u.startswith("https://evil.example") for u in iocs["urls"])
    assert "8.8.8.8" in iocs["ips"]
    assert "powershell" in iocs["suspicious_commands"]
