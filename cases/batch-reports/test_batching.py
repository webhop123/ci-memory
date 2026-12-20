from batching import upload_batches


def test_partial_last_batch():
    assert list(upload_batches(["a", "b", "c"], 2)) == [["a", "b"], ["c"]]


def test_full_last_batch():
    assert list(upload_batches([1, 2, 3, 4], 2)) == [[1, 2], [3, 4]]


def test_small_run():
    assert list(upload_batches([1], 100)) == [[1]]
    assert list(upload_batches([], 100)) == []
