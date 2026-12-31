"""Offers the book tools to other AI programs, such as Claude Code, through the Model Context Protocol.

python mcp_server.py 2554 600     the book's number, and the last paragraph that has been read

The position is set here, by the person who starts the server. The AI program can't see or change it.
"""
import argparse
import sys

from mcp.server import MCPServer

from simplifier.tools import BookTools


def make_server(book_id: str, position: int) -> MCPServer:
    tools = BookTools(book_id, position)
    # the title is left out, so that the program relies on the tools and not on what it knows about the book
    server = MCPServer("book-simplifier", instructions=(
        "Tools for a novel that somebody is reading. They show only what has been read so far. Answer questions about "
        "the novel only from these tools. If they don't answer a question, say that the story has not explained it yet."))
    for tool in tools.all():
        server.add_tool(tool)
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("book", type=int, help="the book's number, such as 2554")
    parser.add_argument("paragraph", type=int, help="the last paragraph that has been read")
    args = parser.parse_args()
    try:
        server = make_server(str(args.book), args.paragraph)
    except FileNotFoundError:
        sys.exit(f"Book {args.book} has not been prepared yet.")
    server.run()  # standard output belongs to the protocol, so nothing may be printed


if __name__ == "__main__":
    main()
