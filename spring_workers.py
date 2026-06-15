from multiprocessing import Process, Lock, Semaphore, Array, Value
import time

# -----------------------------------------------------------------------------------------------------
# helper functions for color output
from colorama import Fore, Style

PICKER_COLORS = [Fore.CYAN, Fore.GREEN, Fore.MAGENTA]

def picker_label(pid):
    color = PICKER_COLORS[pid % len(PICKER_COLORS)]     # pick based on ID
    return f"{color}Picker {pid} |{Style.RESET_ALL}"

def loader_label():
    return f"{Fore.YELLOW}{Style.BRIGHT}Loader |{Style.RESET_ALL}"

# -----------------------------------------------------------------------------------------------------

def picker(pid, tree, rem_fruits, crate, crate_count, tree_lock, crate_lock, 
           crate_slot_sem, loader_sem, tree_bare, active_pickers):
    while True:
        # --- FIRST PICK A FRUIT ---
        tree_lock.acquire()     # lock the tree
        try:
            if rem_fruits.value <= 0: 
                if tree_bare.value == False:
                    tree_bare.value = True   # tree is bare now
                    loader_sem.release()    # sem signal - signal the loader (tree is bare)
                
                # this picker is done because tree has become bare, return to main
                with active_pickers.get_lock():
                    active_pickers.value -= 1
                break

            # Pick the fruit (using the index from the end)
            fruit_id = tree[rem_fruits.value - 1]
            rem_fruits.value -= 1
            print(f"{picker_label(pid)} Picked fruit ID: {fruit_id}. Tree has {rem_fruits.value} left.")
        finally:
            # tree_lock is released
            tree_lock.release()

        # --- NOW PLACING ON CRATE ---
        crate_slot_sem.acquire()    # sem wait - for a slot
        crate_lock.acquire()    # lock the crate

        try:
            slot_index = crate_count.value  # get index a/c to crate_count
            crate[slot_index] = fruit_id    # place in crate slot
            crate_count.value += 1   # increment crate_count
            print(f"{picker_label(pid)} Placed fruit {fruit_id} in slot {crate_count.value}/12.")

            if crate_count.value == 12:
                print(f"{picker_label(pid)} CRATE FULL! Signaling loader...")
                loader_sem.release()    # sem signal - loader replaces crate now (crate is full)
        finally:
            crate_lock.release()

        time.sleep(0.5)    # simulate fruit picking time

    print(f"{picker_label(pid)} Tree is bare. Returning to main.")   # broke out of while loop, if tree is bare



def loader(crate, crate_count, crate_lock, crate_slot_sem, loader_sem, tree_bare, active_pickers):
    no_of_crates = 0    # keep track of total crates
    while True:
        # wait for picker signal if crate is full or tree is bare 
        loader_sem.acquire()   # sem wait (continuous wait)
        crate_lock.acquire()   # signal received, now lock the crate to replace
        try:
            # check if fruits are in the crate
            if crate_count.value > 0:
                print(f"{loader_label()} Placing crate with {crate_count.value} fruits into the truck!")
                print(f"{loader_label()} Crate loaded!")
                time.sleep(1)   # dummy loading time
                no_of_crates += 1

                # --- RESET CRATE ---
                current_count = crate_count.value
                crate_count.value = 0

                # signal filled crate slots as empty now
                for i in range(current_count):
                    crate_slot_sem.release()    # sem signal - slots are empty

                # place new crate when tree is not bare or active pickers are there
                if tree_bare.value == False or active_pickers.value > 0:
                    print(f"{loader_label()} New empty crate placed!")

            # exiting conditions for loader
            if tree_bare.value == True and active_pickers.value == 0 and crate_count.value == 0:
                print(f"{loader_label()} No more fruits; Loader finishing shift. Total {no_of_crates} crates loaded.")
                break
        finally:
            crate_lock.release()    # crate lock is released after modifying

# -----------------------------------------------------------------------------------------------------

if __name__ == "__main__":
    while True:
        fruits = int(input("Enter number of fruits: "))  # custom number of fruits
        if fruits < 0:
            print(f"{Fore.RED}ERROR: Enter a positive integer!")
            continue
        elif fruits > 1000:
            print(f"{Fore.RED}Too many fruits to pick and load!")
            continue
        else:
            try:
                fruits = int(fruits)
                break
            except ValueError:
                print(f"{Fore.RED}ERROR: Enter a valid number of fruits!")

    tree = Array('i', [i for i in range(1, fruits+1)])  # i = integer
    crate = Array('i', 12)  # crate of 12 slots initialized
    crate_count = Value('i', 0)   # 0 fruits in crate at start
    tree_bare = Value('b', False)   # flag to indicate tree is bare or not
    rem_fruits = Value('i', fruits)   # count to know remaining fruits
    active_pickers = Value('i', 3)   # flag to ensure all fruits are picked and placed

    tree_lock = Lock()  # allow only one picker to modify tree
    crate_lock = Lock()  # allow only one process to modify crate

    crate_slot_sem = Semaphore(12)    # forces wait when crate is full i.e. value reaches 0
    loader_sem = Semaphore(0)    # picker signals loader, loader waits continuously when 0

# -----------------------------------------------------------------------------------------------------

    # Creating processes
    # Create 3 picker processes using Process(), target is the function defined and arguments given
    pickers = [Process(target=picker, args=(i, tree, rem_fruits, crate, crate_count, 
                                            tree_lock, crate_lock, crate_slot_sem, 
                                            loader_sem, tree_bare, active_pickers)) for i in range(3)]
    
    # Create the loader process now with loader() function
    loader_process = Process(target=loader, args=(crate, crate_count, crate_lock, 
                                               crate_slot_sem, loader_sem, tree_bare, active_pickers))

    # Start the processes now
    loader_process.start()
    for p in pickers:
        p.start()

    # Joining the processes so that main() does not close itself before all other processes
    for p in pickers:
        p.join()
    loader_process.join()

    print(f"\n{Fore.LIGHTCYAN_EX}Simulation Complete. All fruits harvested and loaded :)")
