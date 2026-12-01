def test_unknown_page_shows_a_friendly_404(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert b"Page not found" in response.data


def test_404_page_links_back_home(client):
    response = client.get("/no-such-page")
    assert b"Back to home" in response.data
