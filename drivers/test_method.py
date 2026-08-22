from learning_platform.agentic_ops.mcp_server import __main__
from learning_platform.stages.html_parser.playwright_bs_parser import parse_marked_text

def main():
    print(parse_marked_text("[[LINK:/docs/en/get-started::Quickstart]]"))
    print(parse_marked_text("https://example.com"))

if __main__:
    main()