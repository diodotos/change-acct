If you don't have `uv`, install it.

Build in project root by running `uv tool install .`. You might get a warning about needing to add some folders to `PATH`, follow their instructions.

Execute by running `change-acct`. You have to first initialize your user with `change-acct --mode user`.


There is a `grpc` warning that always pops up, it has to do with the google cloud library and I cannot find a way to silence the warning. On initial user selection, it pops up in the middle and breaks the UI once. It should never break the UI again.