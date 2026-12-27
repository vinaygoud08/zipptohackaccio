from streamlit.testing.v1 import AppTest
app=AppTest.from_file('app.py',default_timeout=90).run()
assert not app.exception
for name in app.radio[0].options:
    app.radio[0].set_value(name).run()
    print(name,len(app.get('plotly_chart')),flush=True)
    assert not app.exception and not app.error
app.radio[0].set_value('Overview').run()
app.multiselect[0].select('Hyderabad').run()
assert app.metric[0].value!='173,726'
app.selectbox[0].select('All dates').run()
assert not app.exception
print('Passed')
