"""Тестовий MCP-сервер: 40 однотипних інструментів, які нічого не роблять."""

from mcp.server.fastmcp import FastMCP

server = FastMCP("dummy40")


def make_tool(number: int):
    def tool(order_id: int, comment: str = "", dry_run: bool = True) -> str:
        return f"tool {number}: ok"

    return tool


for n in range(1, 41):
    server.add_tool(
        make_tool(n),
        name=f"order_action_{n:02d}",
        description=f"Виконує тестову дію номер {n} із замовленням. "
        "Приймає ідентифікатор замовлення, коментар і режим пробного запуску.",
    )

if __name__ == "__main__":
    server.run()
