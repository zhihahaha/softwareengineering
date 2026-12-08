
from hypothesis import given, settings, strategies as st

from services.security import verify_password


@settings(max_examples=500, deadline=None)
@given(
    password=st.one_of(
        st.text(max_size=64),
        st.none(),
    ),
    encoded=st.one_of(
        st.text(max_size=128),
        st.none(),
    ),
)
def test_verify_password_fuzz(password, encoded):
    """使用自动生成的异常输入测试密码验证函数。"""
    result = verify_password(password, encoded)

    assert isinstance(result, bool)
