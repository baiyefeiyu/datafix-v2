import streamlit as st

# 设置页面配置
st.set_page_config(
    page_title="界面测试",
    page_icon="🧪",
    layout="wide"
)

# 标题
st.title("北元化工物料相似度对比平台 - 界面测试")
st.subheader("如果能看到这些内容，说明界面显示正常")

# 测试各种组件
col1, col2 = st.columns(2)

with col1:
    st.write("左侧列内容")
    st.button("测试按钮")

with col2:
    st.write("右侧列内容")
    st.selectbox("测试下拉框", ["选项1", "选项2", "选项3"])

# 侧边栏
with st.sidebar:
    st.header("侧边栏测试")
    st.write("侧边栏内容应该正常显示")
    nav_options = {
        "🏠 首页": "overview",
        "🔍 测试": "test"
    }
    selected_nav = st.radio("选择功能", options=list(nav_options.keys()))

st.success(f"您选择了: {selected_nav}")