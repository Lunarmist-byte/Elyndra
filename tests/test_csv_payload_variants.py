from csv_reader import CSVReader


def main():
    cases = {
        "05 28 84 66": bytes.fromhex("05 28 84 66"),
        "05,28,84,66": bytes.fromhex("05 28 84 66"),
        "05:28:84:66": bytes.fromhex("05 28 84 66"),
        "05-28-84-66": bytes.fromhex("05 28 84 66"),
        "0x05 0x28 0x84 0x66": bytes.fromhex("05 28 84 66"),
        "05288466": bytes.fromhex("05 28 84 66"),
        "0x05288466": bytes.fromhex("05 28 84 66"),
        "": b"",
    }

    for payload, expected in cases.items():
        actual = CSVReader.parse_payload(payload)
        assert actual == expected, (payload, actual, expected)

    try:
        CSVReader.parse_payload("528")
    except ValueError:
        pass
    else:
        raise AssertionError("Odd-length compact hex payload was accepted")

    try:
        CSVReader.parse_payload("GG")
    except ValueError:
        pass
    else:
        raise AssertionError("Non-hex payload was accepted")

    print("CSV payload format tests passed:", len(cases))
    print("Malformed payload rejection tests passed: 2")


if __name__ == "__main__":
    main()
