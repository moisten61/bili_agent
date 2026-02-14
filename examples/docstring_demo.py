"""演示 Docstring 的各种用法和"输出"

这个文件展示了如何定义和访问 docstring
"""

# ============================================================
# 示例 1: 最简单的 docstring
# ============================================================

def simple_function():
    """这是一个简单的函数"""
    return "Hello"


print("=" * 60)
print("示例 1: 访问 docstring")
print("=" * 60)
print(f"函数名: simple_function")
print(f"Docstring 内容: {simple_function.__doc__}")
print()


# ============================================================
# 示例 2: 多行 docstring
# ============================================================

def calculate_discount(price: float, discount_rate: float) -> float:
    """计算折扣后的价格。
    
    这个函数接收原价和折扣率，返回折扣后的价格。
    
    Args:
        price: 商品原价
        discount_rate: 折扣率（0-1之间的小数）
    
    Returns:
        折扣后的价格
    
    Examples:
        >>> calculate_discount(100, 0.2)
        80.0
    """
    return price * (1 - discount_rate)


print("=" * 60)
print("示例 2: 多行 docstring")
print("=" * 60)
print(f"函数名: calculate_discount")
print(f"Docstring 内容:\n{calculate_discount.__doc__}")
print()


# ============================================================
# 示例 3: 使用 help() 函数
# ============================================================

def send_email(to: str, subject: str, body: str) -> bool:
    """发送电子邮件。
    
    Args:
        to: 收件人邮箱地址
        subject: 邮件主题
        body: 邮件正文
    
    Returns:
        发送成功返回 True，失败返回 False
    """
    print(f"发送邮件到 {to}")
    return True


print("=" * 60)
print("示例 3: 使用 help() 函数")
print("=" * 60)
help(send_email)
print()


# ============================================================
# 示例 4: 使用 inspect 模块
# ============================================================

import inspect


def complex_function(a: int, b: int = 10) -> int:
    """这是一个复杂的函数。
    
    它做了很多事情。
    
    Args:
        a: 第一个参数
        b: 第二个参数，默认为 10
    
    Returns:
        计算结果
    """
    return a + b


print("=" * 60)
print("示例 4: 使用 inspect 模块")
print("=" * 60)
print(f"函数名: complex_function")
print(f"使用 inspect.getdoc():")
print(inspect.getdoc(complex_function))
print()


# ============================================================
# 示例 5: 解析 docstring（类似 Agno 的做法）
# ============================================================

from docstring_parser import parse


def my_tool(prompt: str, filename: str = "output") -> str:
    """使用LLM生成文件内容。
    
    该工具会调用独立的LLM来根据提示生成文件内容。
    生成完成后，文件会保存到临时目录。
    
    Args:
        prompt: 生成文件内容的提示词
        filename: 文件名（不含扩展名），默认为"output"
    
    Returns:
        JSON字符串，包含文件信息
    
    Examples:
        >>> my_tool("生成规划书", "plan")
        '{"success": true}'
    """
    return f'{{"filename": "{filename}"}}'


print("=" * 60)
print("示例 5: 解析 docstring（Agno 的方式）")
print("=" * 60)

# 获取原始 docstring
raw_docstring = inspect.getdoc(my_tool)
print("原始 docstring:")
print(raw_docstring)
print()

# 解析 docstring
parsed = parse(raw_docstring)
print("解析后的结构:")
print(f"  短描述: {parsed.short_description}")
print(f"  长描述: {parsed.long_description}")
print()

print("参数列表:")
for param in parsed.params:
    print(f"  - {param.arg_name}: {param.description}")
print()

print("返回值:")
if parsed.returns:
    print(f"  {parsed.returns.description}")
print()

# 这就是 Agno 提取的 description
description_parts = []
if parsed.short_description:
    description_parts.append(parsed.short_description)
if parsed.long_description:
    description_parts.append(parsed.long_description)

final_description = "\n\n".join(description_parts)
print("最终的 Tool Description (发送给 LLM 的):")
print(final_description)
print()


# ============================================================
# 示例 6: 类的 docstring
# ============================================================

class VideoClip:
    """视频分镜类。
    
    用于表示一个视频分镜的数据。
    
    Attributes:
        clip_number: 分镜编号
        duration_ms: 时长（毫秒）
        text: 分镜文本内容
    """
    
    def __init__(self, clip_number: str, duration_ms: int, text: str):
        """初始化视频分镜。
        
        Args:
            clip_number: 分镜编号
            duration_ms: 时长（毫秒）
            text: 分镜文本内容
        """
        self.clip_number = clip_number
        self.duration_ms = duration_ms
        self.text = text
    
    def get_info(self) -> str:
        """获取分镜信息。
        
        Returns:
            分镜的字符串表示
        """
        return f"{self.clip_number}: {self.text} ({self.duration_ms}ms)"


print("=" * 60)
print("示例 6: 类的 docstring")
print("=" * 60)
print(f"类的 docstring:\n{VideoClip.__doc__}")
print()
print(f"__init__ 方法的 docstring:\n{VideoClip.__init__.__doc__}")
print()
print(f"get_info 方法的 docstring:\n{VideoClip.get_info.__doc__}")
print()


# ============================================================
# 示例 7: 模块的 docstring
# ============================================================

print("=" * 60)
print("示例 7: 模块的 docstring")
print("=" * 60)
print(f"本模块的 docstring:\n{__doc__}")
print()


# ============================================================
# 示例 8: 实际运行看效果
# ============================================================

if __name__ == "__main__":
    print("=" * 60)
    print("示例 8: 实际使用")
    print("=" * 60)
    
    # 调用函数
    result = calculate_discount(100, 0.2)
    print(f"calculate_discount(100, 0.2) = {result}")
    
    # 查看文档
    print("\n查看函数文档:")
    print(calculate_discount.__doc__)
