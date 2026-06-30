"""
Integrand BI — LinkedIn Marketing Agent
Azure Function App entry point
"""
 
import azure.functions as func
from draft_generator import main as draft_generator_main
from publisher import main as publisher_main
 
app = func.FunctionApp()
 
@app.timer_trigger(
    schedule="0 0 7 * * 1-5",
    arg_name="timer",
    run_on_startup=False,
    use_monitor=True
)
def draft_generator(timer: func.TimerRequest) -> None:
    draft_generator_main(timer)


@app.timer_trigger(
    schedule="0 0 7-14 * * 1,3,4,5",
    arg_name="timer",
    run_on_startup=False,
    use_monitor=True
)
def publisher(timer: func.TimerRequest) -> None:
    publisher_main(timer)
 