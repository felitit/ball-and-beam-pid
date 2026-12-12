import threading

from ballbeam.link import LoopbackLink


def test_pair_delivers_both_directions():
    a, b = LoopbackLink.pair()
    a.write("PING\n")
    b.write("A,PING\nE,range\n")
    assert b.read_lines() == ["PING"]
    assert a.read_lines() == ["A,PING", "E,range"]
    assert a.read_lines() == [] and b.read_lines() == []


def test_own_writes_are_not_echoed():
    a, b = LoopbackLink.pair()
    a.write("X\n")
    assert a.read_lines() == []


def test_partial_lines_are_joined_across_writes():
    a, b = LoopbackLink.pair()
    a.write("T,10,")
    assert b.read_lines() == []
    a.write("0.0,1.0,0.0,RUN\nA,PI")
    assert b.read_lines() == ["T,10,0.0,1.0,0.0,RUN"]
    a.write("NG\n")
    assert b.read_lines() == ["A,PING"]


def test_crlf_is_stripped():
    a, b = LoopbackLink.pair()
    a.write("PING\r\n")
    assert b.read_lines() == ["PING"]


def test_close_disconnects_both_ends():
    a, b = LoopbackLink.pair()
    assert a.connected and b.connected
    a.close()
    assert not a.connected and not b.connected
    a.close()  # ikinci kapatma zararsız


def test_write_after_close_is_dropped():
    a, b = LoopbackLink.pair()
    a.close()
    a.write("PING\n")
    b.write("PING\n")
    assert a.read_lines() == [] and b.read_lines() == []


def test_thread_safety_smoke():
    a, b = LoopbackLink.pair()
    n = 1000
    got: list[str] = []

    def writer():
        for i in range(n):
            a.write(f"L,{i}\n")

    t = threading.Thread(target=writer)
    t.start()
    while t.is_alive():
        got.extend(b.read_lines())
    t.join()
    got.extend(b.read_lines())
    assert got == [f"L,{i}" for i in range(n)]
