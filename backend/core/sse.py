import json


async def sse_event(event: str, data: str):
    return f"event: {event}\ndata: {data}\n\n"


async def sse_stream(generator):
    async for chunk in generator:
        formatted = "\ndata: ".join(chunk.split("\n"))
        yield f"data: {formatted}\n\n"
