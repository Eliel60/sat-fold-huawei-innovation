"""Local ingestion: the request body already is a DATA_CONTRACT message or a list of them."""


def messages_from_body(body):
    return body if isinstance(body, list) else [body]
