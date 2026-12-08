import requests
import json

BASE_URL = "https://api.datausa.io/tesseract"
CUBE = "pums_1"


def api_request(endpoint, params=None):
    response = requests.get(
        f"{BASE_URL}/{endpoint}",
        params=params,
        timeout=30
    )

    print("Request URL:", response.url)
    print("Status Code:", response.status_code)

    if not response.ok:
        print("Error Details:", response.text)

    response.raise_for_status()

    return response.json()


def get_members(level):
    params = {
        "cube": CUBE,
        "level": level
    }

    return api_request("members", params)


def get_employment():
    params = {
        "cube": CUBE,
        "drilldowns": "Year",
        "measures": "Total Population",
        "include": "Year:2023"
    }

    return api_request("data.jsonrecords", params)


def test_api():
    params = {
        "cube": "acs_yg_total_population_5",
        "drilldowns": "State,Year",
        "measures": "Population",
        "include": "Year:2023",
        "limit": "100,0"
    }

    return api_request("data.jsonrecords", params)


def main():
    data = test_api()

    print(json.dumps(data, indent=4))


if __name__ == "__main__":
    main()
