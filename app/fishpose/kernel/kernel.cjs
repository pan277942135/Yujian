//region block: polyfills
if (typeof Math.imul === 'undefined') {
  Math.imul = function imul(a, b) {
    return (a & 4.29490176E9) * (b & 65535) + (a & 65535) * (b | 0) | 0;
  };
}
if (typeof ArrayBuffer.isView === 'undefined') {
  ArrayBuffer.isView = function (a) {
    return a != null && a.__proto__ != null && a.__proto__.__proto__ === Int8Array.prototype.__proto__;
  };
}
if (typeof Array.prototype.fill === 'undefined') {
  // Polyfill from https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/fill#Polyfill
  Object.defineProperty(Array.prototype, 'fill', {value: function (value) {
    // Steps 1-2.
    if (this == null) {
      throw new TypeError('this is null or not defined');
    }
    var O = Object(this); // Steps 3-5.
    var len = O.length >>> 0; // Steps 6-7.
    var start = arguments[1];
    var relativeStart = start >> 0; // Step 8.
    var k = relativeStart < 0 ? Math.max(len + relativeStart, 0) : Math.min(relativeStart, len); // Steps 9-10.
    var end = arguments[2];
    var relativeEnd = end === undefined ? len : end >> 0; // Step 11.
    var finalValue = relativeEnd < 0 ? Math.max(len + relativeEnd, 0) : Math.min(relativeEnd, len); // Step 12.
    while (k < finalValue) {
      O[k] = value;
      k++;
    }
    ; // Step 13.
    return O;
  }});
}
[Int8Array, Int16Array, Uint16Array, Int32Array, Float32Array, Float64Array].forEach(function (TypedArray) {
  if (typeof TypedArray.prototype.fill === 'undefined') {
    Object.defineProperty(TypedArray.prototype, 'fill', {value: Array.prototype.fill});
  }
});
[Int8Array, Int16Array, Uint16Array, Int32Array, Float32Array, Float64Array].forEach(function (TypedArray) {
  if (typeof TypedArray.prototype.sort === 'undefined') {
    Object.defineProperty(TypedArray.prototype, 'sort', {value: function (compareFunction) {
      compareFunction = compareFunction || function (a, b) {
        if (a < b)
          return -1;
        if (a > b)
          return 1;
        if (a === b) {
          if (a !== 0)
            return 0;
          var ia = 1 / a;
          return ia === 1 / b ? 0 : ia < 0 ? -1 : 1;
        }
        return a !== a ? b !== b ? 0 : 1 : -1;
      };
      return Array.prototype.sort.call(this, compareFunction || totalOrderComparator);
    }});
  }
});
if (typeof Math.hypot === 'undefined') {
  Math.hypot = function () {
    var y = 0;
    var length = arguments.length;
    for (var i = 0; i < length; i++) {
      if (arguments[i] === Infinity || arguments[i] === -Infinity) {
        return Infinity;
      }
      y += arguments[i] * arguments[i];
    }
    return Math.sqrt(y);
  };
}
if (typeof Math.clz32 === 'undefined') {
  Math.clz32 = function (log, LN2) {
    return function (x) {
      var asUint = x >>> 0;
      if (asUint === 0) {
        return 32;
      }
      return 31 - (log(asUint) / LN2 | 0) | 0; // the "| 0" acts like math.floor
    };
  }(Math.log, Math.LN2);
}
if (typeof Math.sign === 'undefined') {
  Math.sign = function (x) {
    x = +x; // convert to a number
    if (x === 0 || isNaN(x)) {
      return Number(x);
    }
    return x > 0 ? 1 : -1;
  };
}
//endregion
var kernel = function (_) {
  'use strict';
  //region block: imports
  var imul = Math.imul;
  var isView = ArrayBuffer.isView;
  var clz32 = Math.clz32;
  var sign = Math.sign;
  var hypot = Math.hypot;
  //endregion
  //region block: pre-declaration
  initMetadataForInterface(CharSequence, 'CharSequence');
  initMetadataForInterface(Comparable, 'Comparable');
  initMetadataForClass(Number_0, 'Number');
  initMetadataForClass(Char, 'Char', VOID, VOID, [Comparable]);
  initMetadataForInterface(Collection, 'Collection');
  initMetadataForInterface(KtList, 'List', VOID, VOID, [Collection]);
  initMetadataForInterface(Entry, 'Entry');
  initMetadataForInterface(KtMap, 'Map');
  initMetadataForInterface(KtSet, 'Set', VOID, VOID, [Collection]);
  initMetadataForCompanion(Companion);
  initMetadataForClass(Long, 'Long', VOID, Number_0, [Number_0, Comparable]);
  initMetadataForInterface(FunctionAdapter, 'FunctionAdapter');
  initMetadataForClass(arrayIterator$1);
  initMetadataForInterface(Comparator, 'Comparator');
  initMetadataForObject(Unit, 'Unit');
  initMetadataForClass(AbstractCollection, 'AbstractCollection', VOID, VOID, [Collection]);
  initMetadataForClass(AbstractMutableCollection, 'AbstractMutableCollection', VOID, AbstractCollection, [AbstractCollection, Collection]);
  initMetadataForClass(IteratorImpl, 'IteratorImpl');
  initMetadataForClass(AbstractMutableList, 'AbstractMutableList', VOID, AbstractMutableCollection, [AbstractMutableCollection, KtList, Collection]);
  initMetadataForClass(AbstractMap, 'AbstractMap', VOID, VOID, [KtMap]);
  initMetadataForClass(AbstractMutableMap, 'AbstractMutableMap', VOID, AbstractMap, [AbstractMap, KtMap]);
  initMetadataForClass(AbstractMutableSet, 'AbstractMutableSet', VOID, AbstractMutableCollection, [AbstractMutableCollection, KtSet, Collection]);
  initMetadataForCompanion(Companion_0);
  initMetadataForClass(ArrayList, 'ArrayList', ArrayList_init_$Create$, AbstractMutableList, [AbstractMutableList, KtList, Collection]);
  initMetadataForClass(HashMap, 'HashMap', HashMap_init_$Create$, AbstractMutableMap, [AbstractMutableMap, KtMap]);
  initMetadataForClass(HashMapValues, 'HashMapValues', VOID, AbstractMutableCollection, [Collection, AbstractMutableCollection]);
  initMetadataForClass(HashMapEntrySetBase, 'HashMapEntrySetBase', VOID, AbstractMutableSet, [KtSet, Collection, AbstractMutableSet]);
  initMetadataForClass(HashMapEntrySet, 'HashMapEntrySet', VOID, HashMapEntrySetBase);
  initMetadataForClass(HashMapValuesDefault$iterator$1);
  initMetadataForClass(HashMapValuesDefault, 'HashMapValuesDefault', VOID, AbstractMutableCollection);
  initMetadataForCompanion(Companion_1);
  initMetadataForClass(Itr, 'Itr');
  initMetadataForClass(ValuesItr, 'ValuesItr', VOID, Itr);
  initMetadataForClass(EntriesItr, 'EntriesItr', VOID, Itr);
  initMetadataForClass(EntryRef, 'EntryRef', VOID, VOID, [Entry]);
  function containsAllEntries(m) {
    var tmp$ret$0;
    $l$block_0: {
      // Inline function 'kotlin.collections.all' call
      var tmp;
      if (isInterface(m, Collection)) {
        tmp = m.isEmpty_y1axqb_k$();
      } else {
        tmp = false;
      }
      if (tmp) {
        tmp$ret$0 = true;
        break $l$block_0;
      }
      var _iterator__ex2g4s = m.iterator_jk1svi_k$();
      while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
        var element = _iterator__ex2g4s.next_20eer_k$();
        // Inline function 'kotlin.js.unsafeCast' call
        // Inline function 'kotlin.js.asDynamic' call
        var entry = element;
        var tmp_0;
        if (!(entry == null) ? isInterface(entry, Entry) : false) {
          tmp_0 = this.containsOtherEntry_yvdc55_k$(entry);
        } else {
          tmp_0 = false;
        }
        if (!tmp_0) {
          tmp$ret$0 = false;
          break $l$block_0;
        }
      }
      tmp$ret$0 = true;
    }
    return tmp$ret$0;
  }
  initMetadataForInterface(InternalMap, 'InternalMap');
  initMetadataForClass(InternalHashMap, 'InternalHashMap', InternalHashMap_init_$Create$, VOID, [InternalMap]);
  initMetadataForClass(LinkedHashMap, 'LinkedHashMap', LinkedHashMap_init_$Create$, HashMap, [HashMap, KtMap]);
  initMetadataForClass(Exception, 'Exception', Exception_init_$Create$, Error);
  initMetadataForClass(RuntimeException, 'RuntimeException', RuntimeException_init_$Create$, Exception);
  initMetadataForClass(IllegalArgumentException, 'IllegalArgumentException', IllegalArgumentException_init_$Create$, RuntimeException);
  initMetadataForClass(IllegalStateException, 'IllegalStateException', IllegalStateException_init_$Create$, RuntimeException);
  initMetadataForClass(UnsupportedOperationException, 'UnsupportedOperationException', UnsupportedOperationException_init_$Create$, RuntimeException);
  initMetadataForClass(NoSuchElementException, 'NoSuchElementException', NoSuchElementException_init_$Create$, RuntimeException);
  initMetadataForClass(IndexOutOfBoundsException, 'IndexOutOfBoundsException', IndexOutOfBoundsException_init_$Create$, RuntimeException);
  initMetadataForClass(ArithmeticException, 'ArithmeticException', ArithmeticException_init_$Create$, RuntimeException);
  initMetadataForClass(ConcurrentModificationException, 'ConcurrentModificationException', ConcurrentModificationException_init_$Create$, RuntimeException);
  initMetadataForClass(NullPointerException, 'NullPointerException', NullPointerException_init_$Create$, RuntimeException);
  initMetadataForClass(ClassCastException, 'ClassCastException', ClassCastException_init_$Create$, RuntimeException);
  initMetadataForClass(StringBuilder, 'StringBuilder', StringBuilder_init_$Create$_0, VOID, [CharSequence]);
  initMetadataForCompanion(Companion_2);
  initMetadataForClass(AbstractMap$values$1$iterator$1);
  initMetadataForCompanion(Companion_3);
  initMetadataForClass(AbstractMap$values$1, VOID, VOID, AbstractCollection);
  initMetadataForCompanion(Companion_4);
  initMetadataForObject(EmptyIterator, 'EmptyIterator');
  initMetadataForObject(EmptyList, 'EmptyList', VOID, VOID, [KtList]);
  initMetadataForClass(ArrayAsCollection, 'ArrayAsCollection', VOID, VOID, [Collection]);
  initMetadataForClass(IntIterator, 'IntIterator');
  initMetadataForClass(TransformingSequence$iterator$1);
  initMetadataForClass(TransformingSequence, 'TransformingSequence');
  initMetadataForClass(TakeWhileSequence$iterator$1);
  initMetadataForClass(TakeWhileSequence, 'TakeWhileSequence');
  initMetadataForObject(EmptySequence, 'EmptySequence');
  initMetadataForClass(GeneratorSequence$iterator$1);
  initMetadataForClass(GeneratorSequence, 'GeneratorSequence');
  initMetadataForObject(NaturalOrderComparator, 'NaturalOrderComparator', VOID, VOID, [Comparator]);
  initMetadataForCompanion(Companion_5);
  initMetadataForClass(IntProgression, 'IntProgression');
  initMetadataForClass(IntRange, 'IntRange', VOID, IntProgression);
  initMetadataForClass(IntProgressionIterator, 'IntProgressionIterator', VOID, IntIterator);
  initMetadataForCompanion(Companion_6);
  initMetadataForClass(Pair, 'Pair');
  initMetadataForClass(Vote, 'Vote');
  initMetadataForClass(End, 'End');
  initMetadataForObject(InstancePose, 'InstancePose');
  initMetadataForClass(Config, 'Config', Config);
  initMetadataForClass(Verdict, 'Verdict');
  initMetadataForObject(PoseR2, 'PoseR2');
  initMetadataForClass(Result, 'Result');
  initMetadataForClass(Spot, 'Spot');
  initMetadataForClass(sam$kotlin_Comparator$0, 'sam$kotlin_Comparator$0', VOID, VOID, [Comparator, FunctionAdapter]);
  initMetadataForObject(PoseR3, 'PoseR3');
  initMetadataForObject(PoseR31, 'PoseR31');
  //endregion
  function CharSequence() {
  }
  function Comparable() {
  }
  function Number_0() {
  }
  function reversedArray(_this__u8e3s4) {
    // Inline function 'kotlin.collections.isEmpty' call
    if (_this__u8e3s4.length === 0)
      return _this__u8e3s4;
    var result = new Float64Array(_this__u8e3s4.length);
    var lastIndex = get_lastIndex(_this__u8e3s4);
    var inductionVariable = 0;
    if (inductionVariable <= lastIndex)
      do {
        var i = inductionVariable;
        inductionVariable = inductionVariable + 1 | 0;
        result[lastIndex - i | 0] = _this__u8e3s4[i];
      }
       while (!(i === lastIndex));
    return result;
  }
  function get_lastIndex(_this__u8e3s4) {
    return _this__u8e3s4.length - 1 | 0;
  }
  function take(_this__u8e3s4, n) {
    // Inline function 'kotlin.require' call
    if (!(n >= 0)) {
      var message = 'Requested element count ' + n + ' is less than zero.';
      throw IllegalArgumentException_init_$Create$_0(toString_1(message));
    }
    if (n === 0)
      return emptyList();
    if (n >= _this__u8e3s4.length)
      return toList(_this__u8e3s4);
    if (n === 1)
      return listOf(_this__u8e3s4[0]);
    var count = 0;
    var list = ArrayList_init_$Create$_0(n);
    var inductionVariable = 0;
    var last = _this__u8e3s4.length;
    $l$loop: while (inductionVariable < last) {
      var item = _this__u8e3s4[inductionVariable];
      inductionVariable = inductionVariable + 1 | 0;
      list.add_utx5q5_k$(item);
      count = count + 1 | 0;
      if (count === n)
        break $l$loop;
    }
    return list;
  }
  function sum(_this__u8e3s4) {
    var sum = 0.0;
    var inductionVariable = 0;
    var last = _this__u8e3s4.length;
    while (inductionVariable < last) {
      var element = _this__u8e3s4[inductionVariable];
      inductionVariable = inductionVariable + 1 | 0;
      sum = sum + element;
    }
    return sum;
  }
  function joinToString(_this__u8e3s4, separator, prefix, postfix, limit, truncated, transform) {
    separator = separator === VOID ? ', ' : separator;
    prefix = prefix === VOID ? '' : prefix;
    postfix = postfix === VOID ? '' : postfix;
    limit = limit === VOID ? -1 : limit;
    truncated = truncated === VOID ? '...' : truncated;
    transform = transform === VOID ? null : transform;
    return joinTo(_this__u8e3s4, StringBuilder_init_$Create$_0(), separator, prefix, postfix, limit, truncated, transform).toString();
  }
  function toList(_this__u8e3s4) {
    switch (_this__u8e3s4.length) {
      case 0:
        return emptyList();
      case 1:
        return listOf(_this__u8e3s4[0]);
      default:
        return toMutableList(_this__u8e3s4);
    }
  }
  function joinTo(_this__u8e3s4, buffer, separator, prefix, postfix, limit, truncated, transform) {
    separator = separator === VOID ? ', ' : separator;
    prefix = prefix === VOID ? '' : prefix;
    postfix = postfix === VOID ? '' : postfix;
    limit = limit === VOID ? -1 : limit;
    truncated = truncated === VOID ? '...' : truncated;
    transform = transform === VOID ? null : transform;
    buffer.append_jgojdo_k$(prefix);
    var count = 0;
    var inductionVariable = 0;
    var last = _this__u8e3s4.length;
    $l$loop: while (inductionVariable < last) {
      var element = _this__u8e3s4[inductionVariable];
      inductionVariable = inductionVariable + 1 | 0;
      count = count + 1 | 0;
      if (count > 1) {
        buffer.append_jgojdo_k$(separator);
      }
      if (limit < 0 || count <= limit) {
        if (!(transform == null))
          buffer.append_jgojdo_k$(transform(element));
        else
          buffer.append_jgojdo_k$(element.toString());
      } else
        break $l$loop;
    }
    if (limit >= 0 && count > limit) {
      buffer.append_jgojdo_k$(truncated);
    }
    buffer.append_jgojdo_k$(postfix);
    return buffer;
  }
  function toMutableList(_this__u8e3s4) {
    var list = ArrayList_init_$Create$_0(_this__u8e3s4.length);
    var inductionVariable = 0;
    var last = _this__u8e3s4.length;
    while (inductionVariable < last) {
      var item = _this__u8e3s4[inductionVariable];
      inductionVariable = inductionVariable + 1 | 0;
      list.add_utx5q5_k$(item);
    }
    return list;
  }
  function indexOf(_this__u8e3s4, element) {
    if (element == null) {
      var inductionVariable = 0;
      var last = _this__u8e3s4.length - 1 | 0;
      if (inductionVariable <= last)
        do {
          var index = inductionVariable;
          inductionVariable = inductionVariable + 1 | 0;
          if (_this__u8e3s4[index] == null) {
            return index;
          }
        }
         while (inductionVariable <= last);
    } else {
      var inductionVariable_0 = 0;
      var last_0 = _this__u8e3s4.length - 1 | 0;
      if (inductionVariable_0 <= last_0)
        do {
          var index_0 = inductionVariable_0;
          inductionVariable_0 = inductionVariable_0 + 1 | 0;
          if (equals(element, _this__u8e3s4[index_0])) {
            return index_0;
          }
        }
         while (inductionVariable_0 <= last_0);
    }
    return -1;
  }
  function get_lastIndex_0(_this__u8e3s4) {
    return _this__u8e3s4.length - 1 | 0;
  }
  function joinToString_0(_this__u8e3s4, separator, prefix, postfix, limit, truncated, transform) {
    separator = separator === VOID ? ', ' : separator;
    prefix = prefix === VOID ? '' : prefix;
    postfix = postfix === VOID ? '' : postfix;
    limit = limit === VOID ? -1 : limit;
    truncated = truncated === VOID ? '...' : truncated;
    transform = transform === VOID ? null : transform;
    return joinTo_0(_this__u8e3s4, StringBuilder_init_$Create$_0(), separator, prefix, postfix, limit, truncated, transform).toString();
  }
  function joinTo_0(_this__u8e3s4, buffer, separator, prefix, postfix, limit, truncated, transform) {
    separator = separator === VOID ? ', ' : separator;
    prefix = prefix === VOID ? '' : prefix;
    postfix = postfix === VOID ? '' : postfix;
    limit = limit === VOID ? -1 : limit;
    truncated = truncated === VOID ? '...' : truncated;
    transform = transform === VOID ? null : transform;
    buffer.append_jgojdo_k$(prefix);
    var count = 0;
    var inductionVariable = 0;
    var last = _this__u8e3s4.length;
    $l$loop: while (inductionVariable < last) {
      var element = _this__u8e3s4[inductionVariable];
      inductionVariable = inductionVariable + 1 | 0;
      count = count + 1 | 0;
      if (count > 1) {
        buffer.append_jgojdo_k$(separator);
      }
      if (limit < 0 || count <= limit) {
        appendElement(buffer, element, transform);
      } else
        break $l$loop;
    }
    if (limit >= 0 && count > limit) {
      buffer.append_jgojdo_k$(truncated);
    }
    buffer.append_jgojdo_k$(postfix);
    return buffer;
  }
  function joinToString_1(_this__u8e3s4, separator, prefix, postfix, limit, truncated, transform) {
    separator = separator === VOID ? ', ' : separator;
    prefix = prefix === VOID ? '' : prefix;
    postfix = postfix === VOID ? '' : postfix;
    limit = limit === VOID ? -1 : limit;
    truncated = truncated === VOID ? '...' : truncated;
    transform = transform === VOID ? null : transform;
    return joinTo_1(_this__u8e3s4, StringBuilder_init_$Create$_0(), separator, prefix, postfix, limit, truncated, transform).toString();
  }
  function joinTo_1(_this__u8e3s4, buffer, separator, prefix, postfix, limit, truncated, transform) {
    separator = separator === VOID ? ', ' : separator;
    prefix = prefix === VOID ? '' : prefix;
    postfix = postfix === VOID ? '' : postfix;
    limit = limit === VOID ? -1 : limit;
    truncated = truncated === VOID ? '...' : truncated;
    transform = transform === VOID ? null : transform;
    buffer.append_jgojdo_k$(prefix);
    var count = 0;
    var _iterator__ex2g4s = _this__u8e3s4.iterator_jk1svi_k$();
    $l$loop: while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
      var element = _iterator__ex2g4s.next_20eer_k$();
      count = count + 1 | 0;
      if (count > 1) {
        buffer.append_jgojdo_k$(separator);
      }
      if (limit < 0 || count <= limit) {
        appendElement(buffer, element, transform);
      } else
        break $l$loop;
    }
    if (limit >= 0 && count > limit) {
      buffer.append_jgojdo_k$(truncated);
    }
    buffer.append_jgojdo_k$(postfix);
    return buffer;
  }
  function toDoubleArray(_this__u8e3s4) {
    var result = new Float64Array(_this__u8e3s4.get_size_woubt6_k$());
    var index = 0;
    var _iterator__ex2g4s = _this__u8e3s4.iterator_jk1svi_k$();
    while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
      var element = _iterator__ex2g4s.next_20eer_k$();
      var _unary__edvuaz = index;
      index = _unary__edvuaz + 1 | 0;
      result[_unary__edvuaz] = element;
    }
    return result;
  }
  function first(_this__u8e3s4) {
    if (_this__u8e3s4.isEmpty_y1axqb_k$())
      throw NoSuchElementException_init_$Create$_0('List is empty.');
    return _this__u8e3s4.get_c1px32_k$(0);
  }
  function sorted(_this__u8e3s4) {
    if (isInterface(_this__u8e3s4, Collection)) {
      if (_this__u8e3s4.get_size_woubt6_k$() <= 1)
        return toList_0(_this__u8e3s4);
      // Inline function 'kotlin.collections.toTypedArray' call
      var tmp = copyToArray(_this__u8e3s4);
      // Inline function 'kotlin.apply' call
      var this_0 = isArray(tmp) ? tmp : THROW_CCE();
      sort_0(this_0);
      return asList(this_0);
    }
    // Inline function 'kotlin.apply' call
    var this_1 = toMutableList_0(_this__u8e3s4);
    sort_1(this_1);
    return this_1;
  }
  function take_0(_this__u8e3s4, n) {
    // Inline function 'kotlin.require' call
    if (!(n >= 0)) {
      var message = 'Requested element count ' + n + ' is less than zero.';
      throw IllegalArgumentException_init_$Create$_0(toString_1(message));
    }
    if (n === 0)
      return emptyList();
    if (isInterface(_this__u8e3s4, Collection)) {
      if (n >= _this__u8e3s4.get_size_woubt6_k$())
        return toList_0(_this__u8e3s4);
      if (n === 1)
        return listOf(first_0(_this__u8e3s4));
    }
    var count = 0;
    var list = ArrayList_init_$Create$_0(n);
    var _iterator__ex2g4s = _this__u8e3s4.iterator_jk1svi_k$();
    $l$loop: while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
      var item = _iterator__ex2g4s.next_20eer_k$();
      list.add_utx5q5_k$(item);
      count = count + 1 | 0;
      if (count === n)
        break $l$loop;
    }
    return optimizeReadOnlyList(list);
  }
  function sum_0(_this__u8e3s4) {
    var sum = 0.0;
    var _iterator__ex2g4s = _this__u8e3s4.iterator_jk1svi_k$();
    while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
      var element = _iterator__ex2g4s.next_20eer_k$();
      sum = sum + element;
    }
    return sum;
  }
  function toList_0(_this__u8e3s4) {
    if (isInterface(_this__u8e3s4, Collection)) {
      var tmp;
      switch (_this__u8e3s4.get_size_woubt6_k$()) {
        case 0:
          tmp = emptyList();
          break;
        case 1:
          var tmp_0;
          if (isInterface(_this__u8e3s4, KtList)) {
            tmp_0 = _this__u8e3s4.get_c1px32_k$(0);
          } else {
            tmp_0 = _this__u8e3s4.iterator_jk1svi_k$().next_20eer_k$();
          }

          tmp = listOf(tmp_0);
          break;
        default:
          tmp = toMutableList_1(_this__u8e3s4);
          break;
      }
      return tmp;
    }
    return optimizeReadOnlyList(toMutableList_0(_this__u8e3s4));
  }
  function toMutableList_0(_this__u8e3s4) {
    if (isInterface(_this__u8e3s4, Collection))
      return toMutableList_1(_this__u8e3s4);
    return toCollection(_this__u8e3s4, ArrayList_init_$Create$());
  }
  function sortedWith(_this__u8e3s4, comparator) {
    if (isInterface(_this__u8e3s4, Collection)) {
      if (_this__u8e3s4.get_size_woubt6_k$() <= 1)
        return toList_0(_this__u8e3s4);
      // Inline function 'kotlin.collections.toTypedArray' call
      var tmp = copyToArray(_this__u8e3s4);
      // Inline function 'kotlin.apply' call
      var this_0 = isArray(tmp) ? tmp : THROW_CCE();
      sortWith(this_0, comparator);
      return asList(this_0);
    }
    // Inline function 'kotlin.apply' call
    var this_1 = toMutableList_0(_this__u8e3s4);
    sortWith_0(this_1, comparator);
    return this_1;
  }
  function first_0(_this__u8e3s4) {
    if (isInterface(_this__u8e3s4, KtList))
      return first(_this__u8e3s4);
    else {
      var iterator = _this__u8e3s4.iterator_jk1svi_k$();
      if (!iterator.hasNext_bitz1p_k$())
        throw NoSuchElementException_init_$Create$_0('Collection is empty.');
      return iterator.next_20eer_k$();
    }
  }
  function toMutableList_1(_this__u8e3s4) {
    return ArrayList_init_$Create$_1(_this__u8e3s4);
  }
  function toCollection(_this__u8e3s4, destination) {
    var _iterator__ex2g4s = _this__u8e3s4.iterator_jk1svi_k$();
    while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
      var item = _iterator__ex2g4s.next_20eer_k$();
      destination.add_utx5q5_k$(item);
    }
    return destination;
  }
  function until(_this__u8e3s4, to) {
    if (to <= -2147483648)
      return Companion_getInstance_5().EMPTY_1;
    return numberRangeToNumber(_this__u8e3s4, to - 1 | 0);
  }
  function coerceIn(_this__u8e3s4, minimumValue, maximumValue) {
    if (minimumValue > maximumValue)
      throw IllegalArgumentException_init_$Create$_0('Cannot coerce value to an empty range: maximum ' + maximumValue + ' is less than minimum ' + minimumValue + '.');
    if (_this__u8e3s4 < minimumValue)
      return minimumValue;
    if (_this__u8e3s4 > maximumValue)
      return maximumValue;
    return _this__u8e3s4;
  }
  function coerceIn_0(_this__u8e3s4, minimumValue, maximumValue) {
    if (minimumValue > maximumValue)
      throw IllegalArgumentException_init_$Create$_0('Cannot coerce value to an empty range: maximum ' + maximumValue + ' is less than minimum ' + minimumValue + '.');
    if (_this__u8e3s4 < minimumValue)
      return minimumValue;
    if (_this__u8e3s4 > maximumValue)
      return maximumValue;
    return _this__u8e3s4;
  }
  function coerceAtMost(_this__u8e3s4, maximumValue) {
    return _this__u8e3s4 > maximumValue ? maximumValue : _this__u8e3s4;
  }
  function coerceAtLeast(_this__u8e3s4, minimumValue) {
    return _this__u8e3s4 < minimumValue ? minimumValue : _this__u8e3s4;
  }
  function toList_1(_this__u8e3s4) {
    var it = _this__u8e3s4.iterator_jk1svi_k$();
    if (!it.hasNext_bitz1p_k$())
      return emptyList();
    var element = it.next_20eer_k$();
    if (!it.hasNext_bitz1p_k$())
      return listOf(element);
    var dst = ArrayList_init_$Create$();
    dst.add_utx5q5_k$(element);
    while (it.hasNext_bitz1p_k$()) {
      dst.add_utx5q5_k$(it.next_20eer_k$());
    }
    return dst;
  }
  function map(_this__u8e3s4, transform) {
    return new TransformingSequence(_this__u8e3s4, transform);
  }
  function takeWhile(_this__u8e3s4, predicate) {
    return new TakeWhileSequence(_this__u8e3s4, predicate);
  }
  function _Char___init__impl__6a9atx(value) {
    return value;
  }
  function _get_value__a43j40($this) {
    return $this;
  }
  function toString($this) {
    // Inline function 'kotlin.js.unsafeCast' call
    return String.fromCharCode(_get_value__a43j40($this));
  }
  function Char() {
  }
  function KtList() {
  }
  function Collection() {
  }
  function Entry() {
  }
  function KtMap() {
  }
  function KtSet() {
  }
  function toString_0(_this__u8e3s4) {
    var tmp1_elvis_lhs = _this__u8e3s4 == null ? null : toString_1(_this__u8e3s4);
    return tmp1_elvis_lhs == null ? 'null' : tmp1_elvis_lhs;
  }
  function Companion() {
    Companion_instance = this;
    this.MIN_VALUE_1 = new Long(0, -2147483648);
    this.MAX_VALUE_1 = new Long(-1, 2147483647);
    this.SIZE_BYTES_1 = 8;
    this.SIZE_BITS_1 = 64;
  }
  var Companion_instance;
  function Companion_getInstance() {
    if (Companion_instance == null)
      new Companion();
    return Companion_instance;
  }
  function Long(low, high) {
    Companion_getInstance();
    Number_0.call(this);
    this.low_1 = low;
    this.high_1 = high;
  }
  protoOf(Long).compareTo_222nlo_k$ = function (other) {
    return compare(this, other);
  };
  protoOf(Long).compareTo_hpufkf_k$ = function (other) {
    return this.compareTo_222nlo_k$(other instanceof Long ? other : THROW_CCE());
  };
  protoOf(Long).plus_gdf42y_k$ = function (other) {
    return add(this, other);
  };
  protoOf(Long).times_99rz9a_k$ = function (other) {
    return multiply(this, other);
  };
  protoOf(Long).div_c9tht9_k$ = function (other) {
    return divide(this, other);
  };
  protoOf(Long).unaryMinus_6uz0qp_k$ = function () {
    return this.inv_28kx_k$().plus_gdf42y_k$(new Long(1, 0));
  };
  protoOf(Long).inv_28kx_k$ = function () {
    return new Long(~this.low_1, ~this.high_1);
  };
  protoOf(Long).toInt_1tsl84_k$ = function () {
    return this.low_1;
  };
  protoOf(Long).toDouble_ygsx0s_k$ = function () {
    return toNumber(this);
  };
  protoOf(Long).toString = function () {
    return toStringImpl(this, 10);
  };
  protoOf(Long).equals = function (other) {
    var tmp;
    if (other instanceof Long) {
      tmp = equalsLong(this, other);
    } else {
      tmp = false;
    }
    return tmp;
  };
  protoOf(Long).hashCode = function () {
    return hashCode_0(this);
  };
  protoOf(Long).valueOf = function () {
    return this.toDouble_ygsx0s_k$();
  };
  function implement(interfaces) {
    var maxSize = 1;
    var masks = [];
    var inductionVariable = 0;
    var last = interfaces.length;
    while (inductionVariable < last) {
      var i = interfaces[inductionVariable];
      inductionVariable = inductionVariable + 1 | 0;
      var currentSize = maxSize;
      var tmp0_elvis_lhs = i.prototype.$imask$;
      var imask = tmp0_elvis_lhs == null ? i.$imask$ : tmp0_elvis_lhs;
      if (!(imask == null)) {
        masks.push(imask);
        currentSize = imask.length;
      }
      var iid = i.$metadata$.iid;
      var tmp;
      if (iid == null) {
        tmp = null;
      } else {
        // Inline function 'kotlin.let' call
        tmp = bitMaskWith(iid);
      }
      var iidImask = tmp;
      if (!(iidImask == null)) {
        masks.push(iidImask);
        currentSize = Math.max(currentSize, iidImask.length);
      }
      if (currentSize > maxSize) {
        maxSize = currentSize;
      }
    }
    return compositeBitMask(maxSize, masks);
  }
  function bitMaskWith(activeBit) {
    var numberIndex = activeBit >> 5;
    var intArray = new Int32Array(numberIndex + 1 | 0);
    var positionInNumber = activeBit & 31;
    var numberWithSettledBit = 1 << positionInNumber;
    intArray[numberIndex] = intArray[numberIndex] | numberWithSettledBit;
    return intArray;
  }
  function compositeBitMask(capacity, masks) {
    var tmp = 0;
    var tmp_0 = new Int32Array(capacity);
    while (tmp < capacity) {
      var tmp_1 = tmp;
      var result = 0;
      var inductionVariable = 0;
      var last = masks.length;
      while (inductionVariable < last) {
        var mask = masks[inductionVariable];
        inductionVariable = inductionVariable + 1 | 0;
        if (tmp_1 < mask.length) {
          result = result | mask[tmp_1];
        }
      }
      tmp_0[tmp_1] = result;
      tmp = tmp + 1 | 0;
    }
    return tmp_0;
  }
  function isBitSet(_this__u8e3s4, possibleActiveBit) {
    var numberIndex = possibleActiveBit >> 5;
    if (numberIndex > _this__u8e3s4.length)
      return false;
    var positionInNumber = possibleActiveBit & 31;
    var numberWithSettledBit = 1 << positionInNumber;
    return !((_this__u8e3s4[numberIndex] & numberWithSettledBit) === 0);
  }
  function FunctionAdapter() {
  }
  function arrayIterator(array) {
    return new arrayIterator$1(array);
  }
  function arrayIterator$1($array) {
    this.$array_1 = $array;
    this.index_1 = 0;
  }
  protoOf(arrayIterator$1).hasNext_bitz1p_k$ = function () {
    return !(this.index_1 === this.$array_1.length);
  };
  protoOf(arrayIterator$1).next_20eer_k$ = function () {
    var tmp;
    if (!(this.index_1 === this.$array_1.length)) {
      var _unary__edvuaz = this.index_1;
      this.index_1 = _unary__edvuaz + 1 | 0;
      tmp = this.$array_1[_unary__edvuaz];
    } else {
      throw NoSuchElementException_init_$Create$_0('' + this.index_1);
    }
    return tmp;
  };
  function get_buf() {
    _init_properties_bitUtils_kt__nfcg4k();
    return buf;
  }
  var buf;
  function get_bufFloat64() {
    _init_properties_bitUtils_kt__nfcg4k();
    return bufFloat64;
  }
  var bufFloat64;
  var bufFloat32;
  function get_bufInt32() {
    _init_properties_bitUtils_kt__nfcg4k();
    return bufInt32;
  }
  var bufInt32;
  function get_lowIndex() {
    _init_properties_bitUtils_kt__nfcg4k();
    return lowIndex;
  }
  var lowIndex;
  function get_highIndex() {
    _init_properties_bitUtils_kt__nfcg4k();
    return highIndex;
  }
  var highIndex;
  function getNumberHashCode(obj) {
    _init_properties_bitUtils_kt__nfcg4k();
    // Inline function 'kotlin.js.jsBitwiseOr' call
    // Inline function 'kotlin.js.unsafeCast' call
    // Inline function 'kotlin.js.asDynamic' call
    if ((obj | 0) === obj) {
      return numberToInt(obj);
    }
    get_bufFloat64()[0] = obj;
    return imul(get_bufInt32()[get_highIndex()], 31) + get_bufInt32()[get_lowIndex()] | 0;
  }
  var properties_initialized_bitUtils_kt_i2bo3e;
  function _init_properties_bitUtils_kt__nfcg4k() {
    if (!properties_initialized_bitUtils_kt_i2bo3e) {
      properties_initialized_bitUtils_kt_i2bo3e = true;
      buf = new ArrayBuffer(8);
      // Inline function 'kotlin.js.unsafeCast' call
      // Inline function 'kotlin.js.asDynamic' call
      bufFloat64 = new Float64Array(get_buf());
      // Inline function 'kotlin.js.unsafeCast' call
      // Inline function 'kotlin.js.asDynamic' call
      bufFloat32 = new Float32Array(get_buf());
      // Inline function 'kotlin.js.unsafeCast' call
      // Inline function 'kotlin.js.asDynamic' call
      bufInt32 = new Int32Array(get_buf());
      // Inline function 'kotlin.run' call
      get_bufFloat64()[0] = -1.0;
      lowIndex = !(get_bufInt32()[0] === 0) ? 1 : 0;
      highIndex = 1 - get_lowIndex() | 0;
    }
  }
  function arrayToString(array) {
    return joinToString_0(array, ', ', '[', ']', VOID, VOID, arrayToString$lambda);
  }
  function arrayToString$lambda(it) {
    return toString_1(it);
  }
  function compareTo(a, b) {
    var tmp;
    switch (typeof a) {
      case 'number':
        var tmp_0;
        if (typeof b === 'number') {
          tmp_0 = doubleCompareTo(a, b);
        } else {
          if (b instanceof Long) {
            tmp_0 = doubleCompareTo(a, b.toDouble_ygsx0s_k$());
          } else {
            tmp_0 = primitiveCompareTo(a, b);
          }
        }

        tmp = tmp_0;
        break;
      case 'string':
      case 'boolean':
        tmp = primitiveCompareTo(a, b);
        break;
      default:
        tmp = compareToDoNotIntrinsicify(a, b);
        break;
    }
    return tmp;
  }
  function doubleCompareTo(a, b) {
    var tmp;
    if (a < b) {
      tmp = -1;
    } else if (a > b) {
      tmp = 1;
    } else if (a === b) {
      var tmp_0;
      if (a !== 0) {
        tmp_0 = 0;
      } else {
        // Inline function 'kotlin.js.asDynamic' call
        var ia = 1 / a;
        var tmp_1;
        // Inline function 'kotlin.js.asDynamic' call
        if (ia === 1 / b) {
          tmp_1 = 0;
        } else {
          if (ia < 0) {
            tmp_1 = -1;
          } else {
            tmp_1 = 1;
          }
        }
        tmp_0 = tmp_1;
      }
      tmp = tmp_0;
    } else if (a !== a) {
      tmp = b !== b ? 0 : 1;
    } else {
      tmp = -1;
    }
    return tmp;
  }
  function primitiveCompareTo(a, b) {
    return a < b ? -1 : a > b ? 1 : 0;
  }
  function compareToDoNotIntrinsicify(a, b) {
    return a.compareTo_hpufkf_k$(b);
  }
  function getObjectHashCode(obj) {
    // Inline function 'kotlin.js.jsIn' call
    if (!('kotlinHashCodeValue$' in obj)) {
      var hash = calculateRandomHash();
      var descriptor = new Object();
      descriptor.value = hash;
      descriptor.enumerable = false;
      Object.defineProperty(obj, 'kotlinHashCodeValue$', descriptor);
    }
    // Inline function 'kotlin.js.unsafeCast' call
    return obj['kotlinHashCodeValue$'];
  }
  function calculateRandomHash() {
    // Inline function 'kotlin.js.jsBitwiseOr' call
    return Math.random() * 4.294967296E9 | 0;
  }
  function defineProp(obj, name, getter, setter) {
    return Object.defineProperty(obj, name, {configurable: true, get: getter, set: setter});
  }
  function objectCreate(proto) {
    proto = proto === VOID ? null : proto;
    return Object.create(proto);
  }
  function toString_1(o) {
    var tmp;
    if (o == null) {
      tmp = 'null';
    } else if (isArrayish(o)) {
      tmp = '[...]';
    } else if (!(typeof o.toString === 'function')) {
      tmp = anyToString(o);
    } else {
      // Inline function 'kotlin.js.unsafeCast' call
      tmp = o.toString();
    }
    return tmp;
  }
  function anyToString(o) {
    return Object.prototype.toString.call(o);
  }
  function hashCode(obj) {
    if (obj == null)
      return 0;
    var typeOf = typeof obj;
    var tmp;
    switch (typeOf) {
      case 'object':
        tmp = 'function' === typeof obj.hashCode ? obj.hashCode() : getObjectHashCode(obj);
        break;
      case 'function':
        tmp = getObjectHashCode(obj);
        break;
      case 'number':
        tmp = getNumberHashCode(obj);
        break;
      case 'boolean':
        // Inline function 'kotlin.js.unsafeCast' call

        tmp = getBooleanHashCode(obj);
        break;
      case 'string':
        tmp = getStringHashCode(String(obj));
        break;
      case 'bigint':
        tmp = getBigIntHashCode(obj);
        break;
      case 'symbol':
        tmp = getSymbolHashCode(obj);
        break;
      default:
        tmp = function () {
          throw new Error('Unexpected typeof `' + typeOf + '`');
        }();
        break;
    }
    return tmp;
  }
  function getBooleanHashCode(value) {
    return value ? 1231 : 1237;
  }
  function getStringHashCode(str) {
    var hash = 0;
    var length = str.length;
    var inductionVariable = 0;
    var last = length - 1 | 0;
    if (inductionVariable <= last)
      do {
        var i = inductionVariable;
        inductionVariable = inductionVariable + 1 | 0;
        // Inline function 'kotlin.js.asDynamic' call
        var code = str.charCodeAt(i);
        hash = imul(hash, 31) + code | 0;
      }
       while (!(i === last));
    return hash;
  }
  function getBigIntHashCode(value) {
    var shiftNumber = BigInt(32);
    var MASK = BigInt(4.294967295E9);
    var bigNumber = value < 0 ? -value : value;
    var hashCode = 0;
    var signum = value < 0 ? -1 : 1;
    while (bigNumber != 0) {
      // Inline function 'kotlin.js.unsafeCast' call
      var chunk = Number(bigNumber & MASK);
      hashCode = imul(31, hashCode) + chunk | 0;
      bigNumber = bigNumber >> shiftNumber;
    }
    return imul(hashCode, signum);
  }
  function getSymbolHashCode(value) {
    var hashCodeMap = symbolIsSharable(value) ? getSymbolMap() : getSymbolWeakMap();
    var cachedHashCode = hashCodeMap.get(value);
    if (cachedHashCode !== VOID)
      return cachedHashCode;
    var hash = calculateRandomHash();
    hashCodeMap.set(value, hash);
    return hash;
  }
  function symbolIsSharable(symbol) {
    return Symbol.keyFor(symbol) != VOID;
  }
  function getSymbolMap() {
    if (symbolMap === VOID) {
      symbolMap = new Map();
    }
    return symbolMap;
  }
  function getSymbolWeakMap() {
    if (symbolWeakMap === VOID) {
      symbolWeakMap = new WeakMap();
    }
    return symbolWeakMap;
  }
  var symbolMap;
  var symbolWeakMap;
  function equals(obj1, obj2) {
    if (obj1 == null) {
      return obj2 == null;
    }
    if (obj2 == null) {
      return false;
    }
    if (typeof obj1 === 'object' && typeof obj1.equals === 'function') {
      return obj1.equals(obj2);
    }
    if (obj1 !== obj1) {
      return obj2 !== obj2;
    }
    if (typeof obj1 === 'number' && typeof obj2 === 'number') {
      var tmp;
      if (obj1 === obj2) {
        var tmp_0;
        if (obj1 !== 0) {
          tmp_0 = true;
        } else {
          // Inline function 'kotlin.js.asDynamic' call
          var tmp_1 = 1 / obj1;
          // Inline function 'kotlin.js.asDynamic' call
          tmp_0 = tmp_1 === 1 / obj2;
        }
        tmp = tmp_0;
      } else {
        tmp = false;
      }
      return tmp;
    }
    return obj1 === obj2;
  }
  function unboxIntrinsic(x) {
    var message = 'Should be lowered';
    throw IllegalStateException_init_$Create$_0(toString_1(message));
  }
  function captureStack(instance, constructorFunction) {
    if (Error.captureStackTrace != null) {
      Error.captureStackTrace(instance, constructorFunction);
    } else {
      // Inline function 'kotlin.js.asDynamic' call
      instance.stack = (new Error()).stack;
    }
  }
  function protoOf(constructor) {
    return constructor.prototype;
  }
  function extendThrowable(this_, message, cause) {
    Error.call(this_);
    setPropertiesToThrowableInstance(this_, message, cause);
  }
  function setPropertiesToThrowableInstance(this_, message, cause) {
    var errorInfo = calculateErrorInfo(Object.getPrototypeOf(this_));
    if ((errorInfo & 1) === 0) {
      var tmp;
      if (message == null) {
        var tmp_0;
        if (!(message === null)) {
          var tmp1_elvis_lhs = cause == null ? null : cause.toString();
          tmp_0 = tmp1_elvis_lhs == null ? VOID : tmp1_elvis_lhs;
        } else {
          tmp_0 = VOID;
        }
        tmp = tmp_0;
      } else {
        tmp = message;
      }
      this_.message = tmp;
    }
    if ((errorInfo & 2) === 0) {
      this_.cause = cause;
    }
    this_.name = Object.getPrototypeOf(this_).constructor.name;
  }
  function ensureNotNull(v) {
    var tmp;
    if (v == null) {
      THROW_NPE();
    } else {
      tmp = v;
    }
    return tmp;
  }
  function THROW_NPE() {
    throw NullPointerException_init_$Create$();
  }
  function THROW_CCE() {
    throw ClassCastException_init_$Create$();
  }
  function get_ZERO() {
    _init_properties_longJs_kt__elc2w5();
    return ZERO;
  }
  var ZERO;
  function get_ONE() {
    _init_properties_longJs_kt__elc2w5();
    return ONE;
  }
  var ONE;
  function get_NEG_ONE() {
    _init_properties_longJs_kt__elc2w5();
    return NEG_ONE;
  }
  var NEG_ONE;
  function get_MAX_VALUE() {
    _init_properties_longJs_kt__elc2w5();
    return MAX_VALUE;
  }
  var MAX_VALUE;
  function get_MIN_VALUE() {
    _init_properties_longJs_kt__elc2w5();
    return MIN_VALUE;
  }
  var MIN_VALUE;
  function get_TWO_PWR_24_() {
    _init_properties_longJs_kt__elc2w5();
    return TWO_PWR_24_;
  }
  var TWO_PWR_24_;
  function compare(_this__u8e3s4, other) {
    _init_properties_longJs_kt__elc2w5();
    if (equalsLong(_this__u8e3s4, other)) {
      return 0;
    }
    var thisNeg = isNegative(_this__u8e3s4);
    var otherNeg = isNegative(other);
    return thisNeg && !otherNeg ? -1 : !thisNeg && otherNeg ? 1 : isNegative(subtract(_this__u8e3s4, other)) ? -1 : 1;
  }
  function add(_this__u8e3s4, other) {
    _init_properties_longJs_kt__elc2w5();
    var a48 = _this__u8e3s4.high_1 >>> 16 | 0;
    var a32 = _this__u8e3s4.high_1 & 65535;
    var a16 = _this__u8e3s4.low_1 >>> 16 | 0;
    var a00 = _this__u8e3s4.low_1 & 65535;
    var b48 = other.high_1 >>> 16 | 0;
    var b32 = other.high_1 & 65535;
    var b16 = other.low_1 >>> 16 | 0;
    var b00 = other.low_1 & 65535;
    var c48 = 0;
    var c32 = 0;
    var c16 = 0;
    var c00 = 0;
    c00 = c00 + (a00 + b00 | 0) | 0;
    c16 = c16 + (c00 >>> 16 | 0) | 0;
    c00 = c00 & 65535;
    c16 = c16 + (a16 + b16 | 0) | 0;
    c32 = c32 + (c16 >>> 16 | 0) | 0;
    c16 = c16 & 65535;
    c32 = c32 + (a32 + b32 | 0) | 0;
    c48 = c48 + (c32 >>> 16 | 0) | 0;
    c32 = c32 & 65535;
    c48 = c48 + (a48 + b48 | 0) | 0;
    c48 = c48 & 65535;
    return new Long(c16 << 16 | c00, c48 << 16 | c32);
  }
  function subtract(_this__u8e3s4, other) {
    _init_properties_longJs_kt__elc2w5();
    return add(_this__u8e3s4, other.unaryMinus_6uz0qp_k$());
  }
  function multiply(_this__u8e3s4, other) {
    _init_properties_longJs_kt__elc2w5();
    if (isZero(_this__u8e3s4)) {
      return get_ZERO();
    } else if (isZero(other)) {
      return get_ZERO();
    }
    if (equalsLong(_this__u8e3s4, get_MIN_VALUE())) {
      return isOdd(other) ? get_MIN_VALUE() : get_ZERO();
    } else if (equalsLong(other, get_MIN_VALUE())) {
      return isOdd(_this__u8e3s4) ? get_MIN_VALUE() : get_ZERO();
    }
    if (isNegative(_this__u8e3s4)) {
      var tmp;
      if (isNegative(other)) {
        tmp = multiply(negate(_this__u8e3s4), negate(other));
      } else {
        tmp = negate(multiply(negate(_this__u8e3s4), other));
      }
      return tmp;
    } else if (isNegative(other)) {
      return negate(multiply(_this__u8e3s4, negate(other)));
    }
    if (lessThan(_this__u8e3s4, get_TWO_PWR_24_()) && lessThan(other, get_TWO_PWR_24_())) {
      return fromNumber(toNumber(_this__u8e3s4) * toNumber(other));
    }
    var a48 = _this__u8e3s4.high_1 >>> 16 | 0;
    var a32 = _this__u8e3s4.high_1 & 65535;
    var a16 = _this__u8e3s4.low_1 >>> 16 | 0;
    var a00 = _this__u8e3s4.low_1 & 65535;
    var b48 = other.high_1 >>> 16 | 0;
    var b32 = other.high_1 & 65535;
    var b16 = other.low_1 >>> 16 | 0;
    var b00 = other.low_1 & 65535;
    var c48 = 0;
    var c32 = 0;
    var c16 = 0;
    var c00 = 0;
    c00 = c00 + imul(a00, b00) | 0;
    c16 = c16 + (c00 >>> 16 | 0) | 0;
    c00 = c00 & 65535;
    c16 = c16 + imul(a16, b00) | 0;
    c32 = c32 + (c16 >>> 16 | 0) | 0;
    c16 = c16 & 65535;
    c16 = c16 + imul(a00, b16) | 0;
    c32 = c32 + (c16 >>> 16 | 0) | 0;
    c16 = c16 & 65535;
    c32 = c32 + imul(a32, b00) | 0;
    c48 = c48 + (c32 >>> 16 | 0) | 0;
    c32 = c32 & 65535;
    c32 = c32 + imul(a16, b16) | 0;
    c48 = c48 + (c32 >>> 16 | 0) | 0;
    c32 = c32 & 65535;
    c32 = c32 + imul(a00, b32) | 0;
    c48 = c48 + (c32 >>> 16 | 0) | 0;
    c32 = c32 & 65535;
    c48 = c48 + (((imul(a48, b00) + imul(a32, b16) | 0) + imul(a16, b32) | 0) + imul(a00, b48) | 0) | 0;
    c48 = c48 & 65535;
    return new Long(c16 << 16 | c00, c48 << 16 | c32);
  }
  function divide(_this__u8e3s4, other) {
    _init_properties_longJs_kt__elc2w5();
    if (isZero(other)) {
      throw Exception_init_$Create$_0('division by zero');
    } else if (isZero(_this__u8e3s4)) {
      return get_ZERO();
    }
    if (equalsLong(_this__u8e3s4, get_MIN_VALUE())) {
      if (equalsLong(other, get_ONE()) || equalsLong(other, get_NEG_ONE())) {
        return get_MIN_VALUE();
      } else if (equalsLong(other, get_MIN_VALUE())) {
        return get_ONE();
      } else {
        var halfThis = shiftRight(_this__u8e3s4, 1);
        var approx = shiftLeft(halfThis.div_c9tht9_k$(other), 1);
        if (equalsLong(approx, get_ZERO())) {
          return isNegative(other) ? get_ONE() : get_NEG_ONE();
        } else {
          var rem = subtract(_this__u8e3s4, multiply(other, approx));
          return add(approx, rem.div_c9tht9_k$(other));
        }
      }
    } else if (equalsLong(other, get_MIN_VALUE())) {
      return get_ZERO();
    }
    if (isNegative(_this__u8e3s4)) {
      var tmp;
      if (isNegative(other)) {
        tmp = negate(_this__u8e3s4).div_c9tht9_k$(negate(other));
      } else {
        tmp = negate(negate(_this__u8e3s4).div_c9tht9_k$(other));
      }
      return tmp;
    } else if (isNegative(other)) {
      return negate(_this__u8e3s4.div_c9tht9_k$(negate(other)));
    }
    var res = get_ZERO();
    var rem_0 = _this__u8e3s4;
    while (greaterThanOrEqual(rem_0, other)) {
      var approxDouble = toNumber(rem_0) / toNumber(other);
      var approx2 = Math.max(1.0, Math.floor(approxDouble));
      var log2 = Math.ceil(Math.log(approx2) / Math.LN2);
      var delta = log2 <= 48 ? 1.0 : Math.pow(2.0, log2 - 48);
      var approxRes = fromNumber(approx2);
      var approxRem = multiply(approxRes, other);
      while (isNegative(approxRem) || greaterThan(approxRem, rem_0)) {
        approx2 = approx2 - delta;
        approxRes = fromNumber(approx2);
        approxRem = multiply(approxRes, other);
      }
      if (isZero(approxRes)) {
        approxRes = get_ONE();
      }
      res = add(res, approxRes);
      rem_0 = subtract(rem_0, approxRem);
    }
    return res;
  }
  function shiftLeft(_this__u8e3s4, numBits) {
    _init_properties_longJs_kt__elc2w5();
    var numBits_0 = numBits & 63;
    if (numBits_0 === 0) {
      return _this__u8e3s4;
    } else {
      if (numBits_0 < 32) {
        return new Long(_this__u8e3s4.low_1 << numBits_0, _this__u8e3s4.high_1 << numBits_0 | (_this__u8e3s4.low_1 >>> (32 - numBits_0 | 0) | 0));
      } else {
        return new Long(0, _this__u8e3s4.low_1 << (numBits_0 - 32 | 0));
      }
    }
  }
  function shiftRight(_this__u8e3s4, numBits) {
    _init_properties_longJs_kt__elc2w5();
    var numBits_0 = numBits & 63;
    if (numBits_0 === 0) {
      return _this__u8e3s4;
    } else {
      if (numBits_0 < 32) {
        return new Long(_this__u8e3s4.low_1 >>> numBits_0 | 0 | _this__u8e3s4.high_1 << (32 - numBits_0 | 0), _this__u8e3s4.high_1 >> numBits_0);
      } else {
        return new Long(_this__u8e3s4.high_1 >> (numBits_0 - 32 | 0), _this__u8e3s4.high_1 >= 0 ? 0 : -1);
      }
    }
  }
  function toNumber(_this__u8e3s4) {
    _init_properties_longJs_kt__elc2w5();
    return _this__u8e3s4.high_1 * 4.294967296E9 + getLowBitsUnsigned(_this__u8e3s4);
  }
  function toStringImpl(_this__u8e3s4, radix) {
    _init_properties_longJs_kt__elc2w5();
    if (radix < 2 || 36 < radix) {
      throw Exception_init_$Create$_0('radix out of range: ' + radix);
    }
    if (isZero(_this__u8e3s4)) {
      return '0';
    }
    if (isNegative(_this__u8e3s4)) {
      if (equalsLong(_this__u8e3s4, get_MIN_VALUE())) {
        var radixLong = fromInt(radix);
        var div = _this__u8e3s4.div_c9tht9_k$(radixLong);
        var rem = subtract(multiply(div, radixLong), _this__u8e3s4).toInt_1tsl84_k$();
        var tmp = toStringImpl(div, radix);
        // Inline function 'kotlin.js.asDynamic' call
        // Inline function 'kotlin.js.unsafeCast' call
        return tmp + rem.toString(radix);
      } else {
        return '-' + toStringImpl(negate(_this__u8e3s4), radix);
      }
    }
    var digitsPerTime = radix === 2 ? 31 : radix <= 10 ? 9 : radix <= 21 ? 7 : radix <= 35 ? 6 : 5;
    var radixToPower = fromNumber(Math.pow(radix, digitsPerTime));
    var rem_0 = _this__u8e3s4;
    var result = '';
    while (true) {
      var remDiv = rem_0.div_c9tht9_k$(radixToPower);
      var intval = subtract(rem_0, multiply(remDiv, radixToPower)).toInt_1tsl84_k$();
      // Inline function 'kotlin.js.asDynamic' call
      // Inline function 'kotlin.js.unsafeCast' call
      var digits = intval.toString(radix);
      rem_0 = remDiv;
      if (isZero(rem_0)) {
        return digits + result;
      } else {
        while (digits.length < digitsPerTime) {
          digits = '0' + digits;
        }
        result = digits + result;
      }
    }
  }
  function equalsLong(_this__u8e3s4, other) {
    _init_properties_longJs_kt__elc2w5();
    return _this__u8e3s4.high_1 === other.high_1 && _this__u8e3s4.low_1 === other.low_1;
  }
  function hashCode_0(l) {
    _init_properties_longJs_kt__elc2w5();
    return l.low_1 ^ l.high_1;
  }
  function fromInt(value) {
    _init_properties_longJs_kt__elc2w5();
    return new Long(value, value < 0 ? -1 : 0);
  }
  function isNegative(_this__u8e3s4) {
    _init_properties_longJs_kt__elc2w5();
    return _this__u8e3s4.high_1 < 0;
  }
  function isZero(_this__u8e3s4) {
    _init_properties_longJs_kt__elc2w5();
    return _this__u8e3s4.high_1 === 0 && _this__u8e3s4.low_1 === 0;
  }
  function isOdd(_this__u8e3s4) {
    _init_properties_longJs_kt__elc2w5();
    return (_this__u8e3s4.low_1 & 1) === 1;
  }
  function negate(_this__u8e3s4) {
    _init_properties_longJs_kt__elc2w5();
    return _this__u8e3s4.unaryMinus_6uz0qp_k$();
  }
  function lessThan(_this__u8e3s4, other) {
    _init_properties_longJs_kt__elc2w5();
    return compare(_this__u8e3s4, other) < 0;
  }
  function fromNumber(value) {
    _init_properties_longJs_kt__elc2w5();
    if (isNaN_0(value)) {
      return get_ZERO();
    } else if (value <= -9.223372036854776E18) {
      return get_MIN_VALUE();
    } else if (value + 1 >= 9.223372036854776E18) {
      return get_MAX_VALUE();
    } else if (value < 0) {
      return negate(fromNumber(-value));
    } else {
      var twoPwr32 = 4.294967296E9;
      // Inline function 'kotlin.js.jsBitwiseOr' call
      var tmp = value % twoPwr32 | 0;
      // Inline function 'kotlin.js.jsBitwiseOr' call
      var tmp$ret$1 = value / twoPwr32 | 0;
      return new Long(tmp, tmp$ret$1);
    }
  }
  function greaterThan(_this__u8e3s4, other) {
    _init_properties_longJs_kt__elc2w5();
    return compare(_this__u8e3s4, other) > 0;
  }
  function greaterThanOrEqual(_this__u8e3s4, other) {
    _init_properties_longJs_kt__elc2w5();
    return compare(_this__u8e3s4, other) >= 0;
  }
  function getLowBitsUnsigned(_this__u8e3s4) {
    _init_properties_longJs_kt__elc2w5();
    return _this__u8e3s4.low_1 >= 0 ? _this__u8e3s4.low_1 : 4.294967296E9 + _this__u8e3s4.low_1;
  }
  var properties_initialized_longJs_kt_4syf89;
  function _init_properties_longJs_kt__elc2w5() {
    if (!properties_initialized_longJs_kt_4syf89) {
      properties_initialized_longJs_kt_4syf89 = true;
      ZERO = fromInt(0);
      ONE = fromInt(1);
      NEG_ONE = fromInt(-1);
      MAX_VALUE = new Long(-1, 2147483647);
      MIN_VALUE = new Long(0, -2147483648);
      TWO_PWR_24_ = fromInt(16777216);
    }
  }
  function createMetadata(kind, name, defaultConstructor, associatedObjectKey, associatedObjects, suspendArity) {
    var undef = VOID;
    var iid = kind === 'interface' ? generateInterfaceId() : VOID;
    return {kind: kind, simpleName: name, associatedObjectKey: associatedObjectKey, associatedObjects: associatedObjects, suspendArity: suspendArity, $kClass$: undef, defaultConstructor: defaultConstructor, iid: iid};
  }
  function generateInterfaceId() {
    if (globalInterfaceId === VOID) {
      globalInterfaceId = 0;
    }
    // Inline function 'kotlin.js.unsafeCast' call
    globalInterfaceId = globalInterfaceId + 1 | 0;
    // Inline function 'kotlin.js.unsafeCast' call
    return globalInterfaceId;
  }
  var globalInterfaceId;
  function initMetadataFor(kind, ctor, name, defaultConstructor, parent, interfaces, suspendArity, associatedObjectKey, associatedObjects) {
    if (!(parent == null)) {
      ctor.prototype = Object.create(parent.prototype);
      ctor.prototype.constructor = ctor;
    }
    var metadata = createMetadata(kind, name, defaultConstructor, associatedObjectKey, associatedObjects, suspendArity);
    ctor.$metadata$ = metadata;
    if (!(interfaces == null)) {
      var receiver = !equals(metadata.iid, VOID) ? ctor : ctor.prototype;
      receiver.$imask$ = implement(interfaces);
    }
  }
  function initMetadataForClass(ctor, name, defaultConstructor, parent, interfaces, suspendArity, associatedObjectKey, associatedObjects) {
    var kind = 'class';
    initMetadataFor(kind, ctor, name, defaultConstructor, parent, interfaces, suspendArity, associatedObjectKey, associatedObjects);
  }
  function initMetadataForObject(ctor, name, defaultConstructor, parent, interfaces, suspendArity, associatedObjectKey, associatedObjects) {
    var kind = 'object';
    initMetadataFor(kind, ctor, name, defaultConstructor, parent, interfaces, suspendArity, associatedObjectKey, associatedObjects);
  }
  function initMetadataForInterface(ctor, name, defaultConstructor, parent, interfaces, suspendArity, associatedObjectKey, associatedObjects) {
    var kind = 'interface';
    initMetadataFor(kind, ctor, name, defaultConstructor, parent, interfaces, suspendArity, associatedObjectKey, associatedObjects);
  }
  function initMetadataForLambda(ctor, parent, interfaces, suspendArity) {
    initMetadataForClass(ctor, 'Lambda', VOID, parent, interfaces, suspendArity, VOID, VOID);
  }
  function initMetadataForCoroutine(ctor, parent, interfaces, suspendArity) {
    initMetadataForClass(ctor, 'Coroutine', VOID, parent, interfaces, suspendArity, VOID, VOID);
  }
  function initMetadataForFunctionReference(ctor, parent, interfaces, suspendArity) {
    initMetadataForClass(ctor, 'FunctionReference', VOID, parent, interfaces, suspendArity, VOID, VOID);
  }
  function initMetadataForCompanion(ctor, parent, interfaces, suspendArity) {
    initMetadataForObject(ctor, 'Companion', VOID, parent, interfaces, suspendArity, VOID, VOID);
  }
  function numberToInt(a) {
    var tmp;
    if (a instanceof Long) {
      tmp = a.toInt_1tsl84_k$();
    } else {
      tmp = doubleToInt(a);
    }
    return tmp;
  }
  function doubleToInt(a) {
    var tmp;
    if (a > 2147483647) {
      tmp = 2147483647;
    } else if (a < -2147483648) {
      tmp = -2147483648;
    } else {
      // Inline function 'kotlin.js.jsBitwiseOr' call
      tmp = a | 0;
    }
    return tmp;
  }
  function toLong(a) {
    return fromInt(a);
  }
  function numberRangeToNumber(start, endInclusive) {
    return new IntRange(start, endInclusive);
  }
  function isArrayish(o) {
    return isJsArray(o) || isView(o);
  }
  function isJsArray(obj) {
    // Inline function 'kotlin.js.unsafeCast' call
    return Array.isArray(obj);
  }
  function isInterface(obj, iface) {
    return isInterfaceImpl(obj, iface.$metadata$.iid);
  }
  function isInterfaceImpl(obj, iface) {
    // Inline function 'kotlin.js.unsafeCast' call
    var tmp0_elvis_lhs = obj.$imask$;
    var tmp;
    if (tmp0_elvis_lhs == null) {
      return false;
    } else {
      tmp = tmp0_elvis_lhs;
    }
    var mask = tmp;
    return isBitSet(mask, iface);
  }
  function isArray(obj) {
    var tmp;
    if (isJsArray(obj)) {
      // Inline function 'kotlin.js.asDynamic' call
      tmp = !obj.$type$;
    } else {
      tmp = false;
    }
    return tmp;
  }
  function isNumber(a) {
    var tmp;
    if (typeof a === 'number') {
      tmp = true;
    } else {
      tmp = a instanceof Long;
    }
    return tmp;
  }
  function isComparable(value) {
    var type = typeof value;
    return type === 'string' || type === 'boolean' || isNumber(value) || isInterface(value, Comparable);
  }
  function isCharSequence(value) {
    return typeof value === 'string' || isInterface(value, CharSequence);
  }
  function calculateErrorInfo(proto) {
    var tmp0_safe_receiver = proto.constructor;
    var metadata = tmp0_safe_receiver == null ? null : tmp0_safe_receiver.$metadata$;
    var tmp2_safe_receiver = metadata == null ? null : metadata.errorInfo;
    if (tmp2_safe_receiver == null)
      null;
    else {
      // Inline function 'kotlin.let' call
      return tmp2_safe_receiver;
    }
    var result = 0;
    if (hasProp(proto, 'message'))
      result = result | 1;
    if (hasProp(proto, 'cause'))
      result = result | 2;
    if (!(result === 3)) {
      var parentProto = getPrototypeOf(proto);
      if (parentProto != Error.prototype) {
        result = result | calculateErrorInfo(parentProto);
      }
    }
    if (!(metadata == null)) {
      metadata.errorInfo = result;
    }
    return result;
  }
  function hasProp(proto, propName) {
    return proto.hasOwnProperty(propName);
  }
  function getPrototypeOf(obj) {
    return Object.getPrototypeOf(obj);
  }
  function get_VOID() {
    _init_properties_void_kt__3zg9as();
    return VOID;
  }
  var VOID;
  var properties_initialized_void_kt_e4ret2;
  function _init_properties_void_kt__3zg9as() {
    if (!properties_initialized_void_kt_e4ret2) {
      properties_initialized_void_kt_e4ret2 = true;
      VOID = void 0;
    }
  }
  function sort(_this__u8e3s4) {
    // Inline function 'kotlin.js.nativeSort' call
    var comparison = undefined;
    // Inline function 'kotlin.js.asDynamic' call
    _this__u8e3s4.sort(comparison);
  }
  function copyOfRange(_this__u8e3s4, fromIndex, toIndex) {
    Companion_instance_2.checkRangeIndexes_mmy49x_k$(fromIndex, toIndex, _this__u8e3s4.length);
    // Inline function 'kotlin.js.asDynamic' call
    return _this__u8e3s4.slice(fromIndex, toIndex);
  }
  function copyOf(_this__u8e3s4, newSize) {
    // Inline function 'kotlin.require' call
    if (!(newSize >= 0)) {
      var message = 'Invalid new array size: ' + newSize + '.';
      throw IllegalArgumentException_init_$Create$_0(toString_1(message));
    }
    return fillFrom(_this__u8e3s4, new Float64Array(newSize));
  }
  function asList(_this__u8e3s4) {
    // Inline function 'kotlin.js.unsafeCast' call
    // Inline function 'kotlin.js.asDynamic' call
    return new ArrayList(_this__u8e3s4);
  }
  function sort_0(_this__u8e3s4) {
    if (_this__u8e3s4.length > 1) {
      sortArray(_this__u8e3s4);
    }
  }
  function sortWith(_this__u8e3s4, comparator) {
    if (_this__u8e3s4.length > 1) {
      sortArrayWith(_this__u8e3s4, comparator);
    }
  }
  function copyOf_0(_this__u8e3s4, newSize) {
    // Inline function 'kotlin.require' call
    if (!(newSize >= 0)) {
      var message = 'Invalid new array size: ' + newSize + '.';
      throw IllegalArgumentException_init_$Create$_0(toString_1(message));
    }
    return fillFrom(_this__u8e3s4, new Int32Array(newSize));
  }
  function copyOf_1(_this__u8e3s4, newSize) {
    // Inline function 'kotlin.require' call
    if (!(newSize >= 0)) {
      var message = 'Invalid new array size: ' + newSize + '.';
      throw IllegalArgumentException_init_$Create$_0(toString_1(message));
    }
    return arrayCopyResize(_this__u8e3s4, newSize, null);
  }
  function Comparator() {
  }
  function isNaN_0(_this__u8e3s4) {
    return !(_this__u8e3s4 === _this__u8e3s4);
  }
  function isFinite(_this__u8e3s4) {
    return !isInfinite(_this__u8e3s4) && !isNaN_0(_this__u8e3s4);
  }
  function isInfinite(_this__u8e3s4) {
    return _this__u8e3s4 === Infinity || _this__u8e3s4 === -Infinity;
  }
  function takeHighestOneBit(_this__u8e3s4) {
    var tmp;
    if (_this__u8e3s4 === 0) {
      tmp = 0;
    } else {
      // Inline function 'kotlin.countLeadingZeroBits' call
      tmp = 1 << (31 - clz32(_this__u8e3s4) | 0);
    }
    return tmp;
  }
  function Unit() {
  }
  protoOf(Unit).toString = function () {
    return 'kotlin.Unit';
  };
  var Unit_instance;
  function Unit_getInstance() {
    return Unit_instance;
  }
  function collectionToArray(collection) {
    return collectionToArrayCommonImpl(collection);
  }
  function sort_1(_this__u8e3s4) {
    collectionsSort(_this__u8e3s4, naturalOrder());
  }
  function listOf(element) {
    return arrayListOf([element]);
  }
  function checkCountOverflow(count) {
    if (count < 0) {
      throwCountOverflow();
    }
    return count;
  }
  function sortWith_0(_this__u8e3s4, comparator) {
    collectionsSort(_this__u8e3s4, comparator);
  }
  function collectionsSort(list, comparator) {
    if (list.get_size_woubt6_k$() <= 1)
      return Unit_instance;
    var array = copyToArray(list);
    sortArrayWith(array, comparator);
    var inductionVariable = 0;
    var last = array.length;
    if (inductionVariable < last)
      do {
        var i = inductionVariable;
        inductionVariable = inductionVariable + 1 | 0;
        list.set_82063s_k$(i, array[i]);
      }
       while (inductionVariable < last);
  }
  function copyToArray(collection) {
    var tmp;
    // Inline function 'kotlin.js.asDynamic' call
    if (collection.toArray !== undefined) {
      // Inline function 'kotlin.js.asDynamic' call
      // Inline function 'kotlin.js.unsafeCast' call
      tmp = collection.toArray();
    } else {
      // Inline function 'kotlin.js.unsafeCast' call
      // Inline function 'kotlin.js.asDynamic' call
      tmp = collectionToArray(collection);
    }
    return tmp;
  }
  function AbstractMutableCollection() {
    AbstractCollection.call(this);
  }
  protoOf(AbstractMutableCollection).toJSON = function () {
    return this.toArray();
  };
  protoOf(AbstractMutableCollection).checkIsMutable_jn1ih0_k$ = function () {
  };
  function IteratorImpl($outer) {
    this.$this_1 = $outer;
    this.index_1 = 0;
    this.last_1 = -1;
  }
  protoOf(IteratorImpl).hasNext_bitz1p_k$ = function () {
    return this.index_1 < this.$this_1.get_size_woubt6_k$();
  };
  protoOf(IteratorImpl).next_20eer_k$ = function () {
    if (!this.hasNext_bitz1p_k$())
      throw NoSuchElementException_init_$Create$();
    var tmp = this;
    var _unary__edvuaz = this.index_1;
    this.index_1 = _unary__edvuaz + 1 | 0;
    tmp.last_1 = _unary__edvuaz;
    return this.$this_1.get_c1px32_k$(this.last_1);
  };
  function AbstractMutableList() {
    AbstractMutableCollection.call(this);
    this.modCount_1 = 0;
  }
  protoOf(AbstractMutableList).add_utx5q5_k$ = function (element) {
    this.checkIsMutable_jn1ih0_k$();
    this.add_dl6gt3_k$(this.get_size_woubt6_k$(), element);
    return true;
  };
  protoOf(AbstractMutableList).iterator_jk1svi_k$ = function () {
    return new IteratorImpl(this);
  };
  protoOf(AbstractMutableList).contains_aljjnj_k$ = function (element) {
    return this.indexOf_si1fv9_k$(element) >= 0;
  };
  protoOf(AbstractMutableList).indexOf_si1fv9_k$ = function (element) {
    var tmp$ret$1;
    $l$block: {
      // Inline function 'kotlin.collections.indexOfFirst' call
      var index = 0;
      var _iterator__ex2g4s = this.iterator_jk1svi_k$();
      while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
        var item = _iterator__ex2g4s.next_20eer_k$();
        if (equals(item, element)) {
          tmp$ret$1 = index;
          break $l$block;
        }
        index = index + 1 | 0;
      }
      tmp$ret$1 = -1;
    }
    return tmp$ret$1;
  };
  protoOf(AbstractMutableList).equals = function (other) {
    if (other === this)
      return true;
    if (!(!(other == null) ? isInterface(other, KtList) : false))
      return false;
    return Companion_instance_2.orderedEquals_jt170c_k$(this, other);
  };
  protoOf(AbstractMutableList).hashCode = function () {
    return Companion_instance_2.orderedHashCode_srkix_k$(this);
  };
  function AbstractMutableMap() {
    AbstractMap.call(this);
    this.keysView_1 = null;
    this.valuesView_1 = null;
  }
  protoOf(AbstractMutableMap).createValuesView_4isqvv_k$ = function () {
    return new HashMapValuesDefault(this);
  };
  protoOf(AbstractMutableMap).get_values_ksazhn_k$ = function () {
    var tmp0_elvis_lhs = this.valuesView_1;
    var tmp;
    if (tmp0_elvis_lhs == null) {
      // Inline function 'kotlin.also' call
      var this_0 = this.createValuesView_4isqvv_k$();
      this.valuesView_1 = this_0;
      tmp = this_0;
    } else {
      tmp = tmp0_elvis_lhs;
    }
    return tmp;
  };
  function AbstractMutableSet() {
    AbstractMutableCollection.call(this);
  }
  protoOf(AbstractMutableSet).equals = function (other) {
    if (other === this)
      return true;
    if (!(!(other == null) ? isInterface(other, KtSet) : false))
      return false;
    return Companion_instance_4.setEquals_mjzluv_k$(this, other);
  };
  protoOf(AbstractMutableSet).hashCode = function () {
    return Companion_instance_4.unorderedHashCode_8c2ypq_k$(this);
  };
  function arrayOfUninitializedElements(capacity) {
    // Inline function 'kotlin.require' call
    if (!(capacity >= 0)) {
      var message = 'capacity must be non-negative.';
      throw IllegalArgumentException_init_$Create$_0(toString_1(message));
    }
    // Inline function 'kotlin.arrayOfNulls' call
    // Inline function 'kotlin.js.unsafeCast' call
    // Inline function 'kotlin.js.asDynamic' call
    return Array(capacity);
  }
  function resetRange(_this__u8e3s4, fromIndex, toIndex) {
    // Inline function 'kotlin.js.nativeFill' call
    // Inline function 'kotlin.js.asDynamic' call
    _this__u8e3s4.fill(null, fromIndex, toIndex);
  }
  function copyOfUninitializedElements(_this__u8e3s4, newSize) {
    // Inline function 'kotlin.js.unsafeCast' call
    // Inline function 'kotlin.js.asDynamic' call
    return copyOf_1(_this__u8e3s4, newSize);
  }
  function Companion_0() {
    Companion_instance_0 = this;
    var tmp = this;
    // Inline function 'kotlin.also' call
    var this_0 = ArrayList_init_$Create$_0(0);
    this_0.isReadOnly_1 = true;
    tmp.Empty_1 = this_0;
  }
  var Companion_instance_0;
  function Companion_getInstance_0() {
    if (Companion_instance_0 == null)
      new Companion_0();
    return Companion_instance_0;
  }
  function ArrayList_init_$Init$($this) {
    // Inline function 'kotlin.emptyArray' call
    var tmp$ret$0 = [];
    ArrayList.call($this, tmp$ret$0);
    return $this;
  }
  function ArrayList_init_$Create$() {
    return ArrayList_init_$Init$(objectCreate(protoOf(ArrayList)));
  }
  function ArrayList_init_$Init$_0(initialCapacity, $this) {
    // Inline function 'kotlin.emptyArray' call
    var tmp$ret$0 = [];
    ArrayList.call($this, tmp$ret$0);
    // Inline function 'kotlin.require' call
    if (!(initialCapacity >= 0)) {
      var message = 'Negative initial capacity: ' + initialCapacity;
      throw IllegalArgumentException_init_$Create$_0(toString_1(message));
    }
    return $this;
  }
  function ArrayList_init_$Create$_0(initialCapacity) {
    return ArrayList_init_$Init$_0(initialCapacity, objectCreate(protoOf(ArrayList)));
  }
  function ArrayList_init_$Init$_1(elements, $this) {
    // Inline function 'kotlin.collections.toTypedArray' call
    var tmp$ret$0 = copyToArray(elements);
    ArrayList.call($this, tmp$ret$0);
    return $this;
  }
  function ArrayList_init_$Create$_1(elements) {
    return ArrayList_init_$Init$_1(elements, objectCreate(protoOf(ArrayList)));
  }
  function rangeCheck($this, index) {
    // Inline function 'kotlin.apply' call
    Companion_instance_2.checkElementIndex_s0yg86_k$(index, $this.get_size_woubt6_k$());
    return index;
  }
  function insertionRangeCheck($this, index) {
    // Inline function 'kotlin.apply' call
    Companion_instance_2.checkPositionIndex_w4k0on_k$(index, $this.get_size_woubt6_k$());
    return index;
  }
  function ArrayList(array) {
    Companion_getInstance_0();
    AbstractMutableList.call(this);
    this.array_1 = array;
    this.isReadOnly_1 = false;
  }
  protoOf(ArrayList).get_size_woubt6_k$ = function () {
    return this.array_1.length;
  };
  protoOf(ArrayList).get_c1px32_k$ = function (index) {
    var tmp = this.array_1[rangeCheck(this, index)];
    return (tmp == null ? true : !(tmp == null)) ? tmp : THROW_CCE();
  };
  protoOf(ArrayList).set_82063s_k$ = function (index, element) {
    this.checkIsMutable_jn1ih0_k$();
    rangeCheck(this, index);
    // Inline function 'kotlin.apply' call
    var this_0 = this.array_1[index];
    this.array_1[index] = element;
    var tmp = this_0;
    return (tmp == null ? true : !(tmp == null)) ? tmp : THROW_CCE();
  };
  protoOf(ArrayList).add_utx5q5_k$ = function (element) {
    this.checkIsMutable_jn1ih0_k$();
    // Inline function 'kotlin.js.asDynamic' call
    this.array_1.push(element);
    this.modCount_1 = this.modCount_1 + 1 | 0;
    return true;
  };
  protoOf(ArrayList).add_dl6gt3_k$ = function (index, element) {
    this.checkIsMutable_jn1ih0_k$();
    // Inline function 'kotlin.js.asDynamic' call
    this.array_1.splice(insertionRangeCheck(this, index), 0, element);
    this.modCount_1 = this.modCount_1 + 1 | 0;
  };
  protoOf(ArrayList).indexOf_si1fv9_k$ = function (element) {
    return indexOf(this.array_1, element);
  };
  protoOf(ArrayList).toString = function () {
    return arrayToString(this.array_1);
  };
  protoOf(ArrayList).toArray_jjyjqa_k$ = function () {
    return [].slice.call(this.array_1);
  };
  protoOf(ArrayList).toArray = function () {
    return this.toArray_jjyjqa_k$();
  };
  protoOf(ArrayList).checkIsMutable_jn1ih0_k$ = function () {
    if (this.isReadOnly_1)
      throw UnsupportedOperationException_init_$Create$();
  };
  var _stableSortingIsSupported;
  function sortArrayWith(array, comparator) {
    if (getStableSortingIsSupported()) {
      var comparison = sortArrayWith$lambda(comparator);
      // Inline function 'kotlin.js.asDynamic' call
      array.sort(comparison);
    } else {
      // Inline function 'kotlin.js.unsafeCast' call
      // Inline function 'kotlin.js.asDynamic' call
      mergeSort(array, 0, get_lastIndex_0(array), comparator);
    }
  }
  function sortArray(array) {
    if (getStableSortingIsSupported()) {
      var comparison = sortArray$lambda;
      // Inline function 'kotlin.js.asDynamic' call
      array.sort(comparison);
    } else {
      // Inline function 'kotlin.js.unsafeCast' call
      // Inline function 'kotlin.js.asDynamic' call
      mergeSort(array, 0, get_lastIndex_0(array), naturalOrder());
    }
  }
  function getStableSortingIsSupported() {
    var tmp0_safe_receiver = _stableSortingIsSupported;
    if (tmp0_safe_receiver == null)
      null;
    else {
      // Inline function 'kotlin.let' call
      return tmp0_safe_receiver;
    }
    _stableSortingIsSupported = false;
    // Inline function 'kotlin.js.unsafeCast' call
    var array = [];
    var inductionVariable = 0;
    if (inductionVariable < 600)
      do {
        var index = inductionVariable;
        inductionVariable = inductionVariable + 1 | 0;
        // Inline function 'kotlin.js.asDynamic' call
        array.push(index);
      }
       while (inductionVariable < 600);
    var comparison = getStableSortingIsSupported$lambda;
    // Inline function 'kotlin.js.asDynamic' call
    array.sort(comparison);
    var inductionVariable_0 = 1;
    var last = array.length;
    if (inductionVariable_0 < last)
      do {
        var index_0 = inductionVariable_0;
        inductionVariable_0 = inductionVariable_0 + 1 | 0;
        var a = array[index_0 - 1 | 0];
        var b = array[index_0];
        if ((a & 3) === (b & 3) && a >= b)
          return false;
      }
       while (inductionVariable_0 < last);
    _stableSortingIsSupported = true;
    return true;
  }
  function mergeSort(array, start, endInclusive, comparator) {
    // Inline function 'kotlin.arrayOfNulls' call
    var size = array.length;
    // Inline function 'kotlin.js.unsafeCast' call
    // Inline function 'kotlin.js.asDynamic' call
    var buffer = Array(size);
    var result = mergeSort_0(array, buffer, start, endInclusive, comparator);
    if (!(result === array)) {
      var inductionVariable = start;
      if (inductionVariable <= endInclusive)
        do {
          var i = inductionVariable;
          inductionVariable = inductionVariable + 1 | 0;
          array[i] = result[i];
        }
         while (!(i === endInclusive));
    }
  }
  function mergeSort_0(array, buffer, start, end, comparator) {
    if (start === end) {
      return array;
    }
    var median = (start + end | 0) / 2 | 0;
    var left = mergeSort_0(array, buffer, start, median, comparator);
    var right = mergeSort_0(array, buffer, median + 1 | 0, end, comparator);
    var target = left === buffer ? array : buffer;
    var leftIndex = start;
    var rightIndex = median + 1 | 0;
    var inductionVariable = start;
    if (inductionVariable <= end)
      do {
        var i = inductionVariable;
        inductionVariable = inductionVariable + 1 | 0;
        if (leftIndex <= median && rightIndex <= end) {
          var leftValue = left[leftIndex];
          var rightValue = right[rightIndex];
          if (comparator.compare(leftValue, rightValue) <= 0) {
            target[i] = leftValue;
            leftIndex = leftIndex + 1 | 0;
          } else {
            target[i] = rightValue;
            rightIndex = rightIndex + 1 | 0;
          }
        } else if (leftIndex <= median) {
          target[i] = left[leftIndex];
          leftIndex = leftIndex + 1 | 0;
        } else {
          target[i] = right[rightIndex];
          rightIndex = rightIndex + 1 | 0;
        }
      }
       while (!(i === end));
    return target;
  }
  function sortArrayWith$lambda($comparator) {
    return function (a, b) {
      return $comparator.compare(a, b);
    };
  }
  function sortArray$lambda(a, b) {
    return compareTo(a, b);
  }
  function getStableSortingIsSupported$lambda(a, b) {
    return (a & 3) - (b & 3) | 0;
  }
  function HashMap_init_$Init$(internalMap, $this) {
    AbstractMutableMap.call($this);
    HashMap.call($this);
    $this.internalMap_1 = internalMap;
    return $this;
  }
  function HashMap_init_$Init$_0($this) {
    HashMap_init_$Init$(InternalHashMap_init_$Create$(), $this);
    return $this;
  }
  function HashMap_init_$Create$() {
    return HashMap_init_$Init$_0(objectCreate(protoOf(HashMap)));
  }
  protoOf(HashMap).containsKey_aw81wo_k$ = function (key) {
    return this.internalMap_1.contains_vbgn2f_k$(key);
  };
  protoOf(HashMap).containsValue_yf2ykl_k$ = function (value) {
    return this.internalMap_1.containsValue_yf2ykl_k$(value);
  };
  protoOf(HashMap).createValuesView_4isqvv_k$ = function () {
    return new HashMapValues(this.internalMap_1);
  };
  protoOf(HashMap).get_entries_p20ztl_k$ = function () {
    var tmp0_elvis_lhs = this.entriesView_1;
    var tmp;
    if (tmp0_elvis_lhs == null) {
      // Inline function 'kotlin.also' call
      var this_0 = new HashMapEntrySet(this.internalMap_1);
      this.entriesView_1 = this_0;
      tmp = this_0;
    } else {
      tmp = tmp0_elvis_lhs;
    }
    return tmp;
  };
  protoOf(HashMap).get_wei43m_k$ = function (key) {
    return this.internalMap_1.get_wei43m_k$(key);
  };
  protoOf(HashMap).put_4fpzoq_k$ = function (key, value) {
    return this.internalMap_1.put_4fpzoq_k$(key, value);
  };
  protoOf(HashMap).get_size_woubt6_k$ = function () {
    return this.internalMap_1.get_size_woubt6_k$();
  };
  function HashMap() {
    this.entriesView_1 = null;
  }
  function HashMapValues(backing) {
    AbstractMutableCollection.call(this);
    this.backing_1 = backing;
  }
  protoOf(HashMapValues).get_size_woubt6_k$ = function () {
    return this.backing_1.get_size_woubt6_k$();
  };
  protoOf(HashMapValues).isEmpty_y1axqb_k$ = function () {
    return this.backing_1.get_size_woubt6_k$() === 0;
  };
  protoOf(HashMapValues).contains_m22g8e_k$ = function (element) {
    return this.backing_1.containsValue_yf2ykl_k$(element);
  };
  protoOf(HashMapValues).contains_aljjnj_k$ = function (element) {
    if (!(element == null ? true : !(element == null)))
      return false;
    return this.contains_m22g8e_k$((element == null ? true : !(element == null)) ? element : THROW_CCE());
  };
  protoOf(HashMapValues).add_sqnzo4_k$ = function (element) {
    throw UnsupportedOperationException_init_$Create$();
  };
  protoOf(HashMapValues).add_utx5q5_k$ = function (element) {
    return this.add_sqnzo4_k$((element == null ? true : !(element == null)) ? element : THROW_CCE());
  };
  protoOf(HashMapValues).iterator_jk1svi_k$ = function () {
    return this.backing_1.valuesIterator_3ptos0_k$();
  };
  function HashMapEntrySet(backing) {
    HashMapEntrySetBase.call(this, backing);
  }
  protoOf(HashMapEntrySet).iterator_jk1svi_k$ = function () {
    return this.backing_1.entriesIterator_or017i_k$();
  };
  function HashMapEntrySetBase(backing) {
    AbstractMutableSet.call(this);
    this.backing_1 = backing;
  }
  protoOf(HashMapEntrySetBase).get_size_woubt6_k$ = function () {
    return this.backing_1.get_size_woubt6_k$();
  };
  protoOf(HashMapEntrySetBase).isEmpty_y1axqb_k$ = function () {
    return this.backing_1.get_size_woubt6_k$() === 0;
  };
  protoOf(HashMapEntrySetBase).contains_pftbw2_k$ = function (element) {
    return this.backing_1.containsEntry_jg6xfi_k$(element);
  };
  protoOf(HashMapEntrySetBase).contains_aljjnj_k$ = function (element) {
    if (!(!(element == null) ? isInterface(element, Entry) : false))
      return false;
    return this.contains_pftbw2_k$((!(element == null) ? isInterface(element, Entry) : false) ? element : THROW_CCE());
  };
  protoOf(HashMapEntrySetBase).add_k8z7xs_k$ = function (element) {
    throw UnsupportedOperationException_init_$Create$();
  };
  protoOf(HashMapEntrySetBase).add_utx5q5_k$ = function (element) {
    return this.add_k8z7xs_k$((!(element == null) ? isInterface(element, Entry) : false) ? element : THROW_CCE());
  };
  protoOf(HashMapEntrySetBase).containsAll_bwkf3g_k$ = function (elements) {
    return this.backing_1.containsAllEntries_m9iqdx_k$(elements);
  };
  function HashMapValuesDefault$iterator$1($entryIterator) {
    this.$entryIterator_1 = $entryIterator;
  }
  protoOf(HashMapValuesDefault$iterator$1).hasNext_bitz1p_k$ = function () {
    return this.$entryIterator_1.hasNext_bitz1p_k$();
  };
  protoOf(HashMapValuesDefault$iterator$1).next_20eer_k$ = function () {
    return this.$entryIterator_1.next_20eer_k$().get_value_j01efc_k$();
  };
  function HashMapValuesDefault(backingMap) {
    AbstractMutableCollection.call(this);
    this.backingMap_1 = backingMap;
  }
  protoOf(HashMapValuesDefault).add_sqnzo4_k$ = function (element) {
    throw UnsupportedOperationException_init_$Create$_0('Add is not supported on values');
  };
  protoOf(HashMapValuesDefault).add_utx5q5_k$ = function (element) {
    return this.add_sqnzo4_k$((element == null ? true : !(element == null)) ? element : THROW_CCE());
  };
  protoOf(HashMapValuesDefault).contains_m22g8e_k$ = function (element) {
    return this.backingMap_1.containsValue_yf2ykl_k$(element);
  };
  protoOf(HashMapValuesDefault).contains_aljjnj_k$ = function (element) {
    if (!(element == null ? true : !(element == null)))
      return false;
    return this.contains_m22g8e_k$((element == null ? true : !(element == null)) ? element : THROW_CCE());
  };
  protoOf(HashMapValuesDefault).iterator_jk1svi_k$ = function () {
    var entryIterator = this.backingMap_1.get_entries_p20ztl_k$().iterator_jk1svi_k$();
    return new HashMapValuesDefault$iterator$1(entryIterator);
  };
  protoOf(HashMapValuesDefault).get_size_woubt6_k$ = function () {
    return this.backingMap_1.get_size_woubt6_k$();
  };
  function computeHashSize($this, capacity) {
    return takeHighestOneBit(imul(coerceAtLeast(capacity, 1), 3));
  }
  function computeShift($this, hashSize) {
    // Inline function 'kotlin.countLeadingZeroBits' call
    return clz32(hashSize) + 1 | 0;
  }
  function checkForComodification($this) {
    if (!($this.map_1.modCount_1 === $this.expectedModCount_1))
      throw ConcurrentModificationException_init_$Create$_0('The backing map has been modified after this entry was obtained.');
  }
  function InternalHashMap_init_$Init$($this) {
    InternalHashMap_init_$Init$_0(8, $this);
    return $this;
  }
  function InternalHashMap_init_$Create$() {
    return InternalHashMap_init_$Init$(objectCreate(protoOf(InternalHashMap)));
  }
  function InternalHashMap_init_$Init$_0(initialCapacity, $this) {
    InternalHashMap.call($this, arrayOfUninitializedElements(initialCapacity), null, new Int32Array(initialCapacity), new Int32Array(computeHashSize(Companion_instance_1, initialCapacity)), 2, 0);
    return $this;
  }
  function _get_capacity__a9k9f3($this) {
    return $this.keysArray_1.length;
  }
  function _get_hashSize__tftcho($this) {
    return $this.hashArray_1.length;
  }
  function registerModification($this) {
    $this.modCount_1 = $this.modCount_1 + 1 | 0;
  }
  function ensureExtraCapacity($this, n) {
    if (shouldCompact($this, n)) {
      compact($this, true);
    } else {
      ensureCapacity($this, $this.length_1 + n | 0);
    }
  }
  function shouldCompact($this, extraCapacity) {
    var spareCapacity = _get_capacity__a9k9f3($this) - $this.length_1 | 0;
    var gaps = $this.length_1 - $this.get_size_woubt6_k$() | 0;
    return spareCapacity < extraCapacity && (gaps + spareCapacity | 0) >= extraCapacity && gaps >= (_get_capacity__a9k9f3($this) / 4 | 0);
  }
  function ensureCapacity($this, minCapacity) {
    if (minCapacity < 0)
      throw RuntimeException_init_$Create$_0('too many elements');
    if (minCapacity > _get_capacity__a9k9f3($this)) {
      var newSize = Companion_instance_2.newCapacity_k5ozfy_k$(_get_capacity__a9k9f3($this), minCapacity);
      $this.keysArray_1 = copyOfUninitializedElements($this.keysArray_1, newSize);
      var tmp = $this;
      var tmp0_safe_receiver = $this.valuesArray_1;
      tmp.valuesArray_1 = tmp0_safe_receiver == null ? null : copyOfUninitializedElements(tmp0_safe_receiver, newSize);
      $this.presenceArray_1 = copyOf_0($this.presenceArray_1, newSize);
      var newHashSize = computeHashSize(Companion_instance_1, newSize);
      if (newHashSize > _get_hashSize__tftcho($this)) {
        rehash($this, newHashSize);
      }
    }
  }
  function allocateValuesArray($this) {
    var curValuesArray = $this.valuesArray_1;
    if (!(curValuesArray == null))
      return curValuesArray;
    var newValuesArray = arrayOfUninitializedElements(_get_capacity__a9k9f3($this));
    $this.valuesArray_1 = newValuesArray;
    return newValuesArray;
  }
  function hash($this, key) {
    return key == null ? 0 : imul(hashCode(key), -1640531527) >>> $this.hashShift_1 | 0;
  }
  function compact($this, updateHashArray) {
    var i = 0;
    var j = 0;
    var valuesArray = $this.valuesArray_1;
    while (i < $this.length_1) {
      var hash = $this.presenceArray_1[i];
      if (hash >= 0) {
        $this.keysArray_1[j] = $this.keysArray_1[i];
        if (!(valuesArray == null)) {
          valuesArray[j] = valuesArray[i];
        }
        if (updateHashArray) {
          $this.presenceArray_1[j] = hash;
          $this.hashArray_1[hash] = j + 1 | 0;
        }
        j = j + 1 | 0;
      }
      i = i + 1 | 0;
    }
    resetRange($this.keysArray_1, j, $this.length_1);
    if (valuesArray == null)
      null;
    else {
      resetRange(valuesArray, j, $this.length_1);
    }
    $this.length_1 = j;
  }
  function rehash($this, newHashSize) {
    registerModification($this);
    if ($this.length_1 > $this._size_1) {
      compact($this, false);
    }
    $this.hashArray_1 = new Int32Array(newHashSize);
    $this.hashShift_1 = computeShift(Companion_instance_1, newHashSize);
    var i = 0;
    while (i < $this.length_1) {
      var _unary__edvuaz = i;
      i = _unary__edvuaz + 1 | 0;
      if (!putRehash($this, _unary__edvuaz)) {
        throw IllegalStateException_init_$Create$_0('This cannot happen with fixed magic multiplier and grow-only hash array. Have object hashCodes changed?');
      }
    }
  }
  function putRehash($this, i) {
    var hash_0 = hash($this, $this.keysArray_1[i]);
    var probesLeft = $this.maxProbeDistance_1;
    while (true) {
      var index = $this.hashArray_1[hash_0];
      if (index === 0) {
        $this.hashArray_1[hash_0] = i + 1 | 0;
        $this.presenceArray_1[i] = hash_0;
        return true;
      }
      probesLeft = probesLeft - 1 | 0;
      if (probesLeft < 0)
        return false;
      var _unary__edvuaz = hash_0;
      hash_0 = _unary__edvuaz - 1 | 0;
      if (_unary__edvuaz === 0)
        hash_0 = _get_hashSize__tftcho($this) - 1 | 0;
    }
  }
  function findKey($this, key) {
    var hash_0 = hash($this, key);
    var probesLeft = $this.maxProbeDistance_1;
    while (true) {
      var index = $this.hashArray_1[hash_0];
      if (index === 0)
        return -1;
      if (index > 0 && equals($this.keysArray_1[index - 1 | 0], key))
        return index - 1 | 0;
      probesLeft = probesLeft - 1 | 0;
      if (probesLeft < 0)
        return -1;
      var _unary__edvuaz = hash_0;
      hash_0 = _unary__edvuaz - 1 | 0;
      if (_unary__edvuaz === 0)
        hash_0 = _get_hashSize__tftcho($this) - 1 | 0;
    }
  }
  function findValue($this, value) {
    var i = $this.length_1;
    $l$loop: while (true) {
      i = i - 1 | 0;
      if (!(i >= 0)) {
        break $l$loop;
      }
      if ($this.presenceArray_1[i] >= 0 && equals(ensureNotNull($this.valuesArray_1)[i], value))
        return i;
    }
    return -1;
  }
  function addKey($this, key) {
    $this.checkIsMutable_h5js84_k$();
    retry: while (true) {
      var hash_0 = hash($this, key);
      var tentativeMaxProbeDistance = coerceAtMost(imul($this.maxProbeDistance_1, 2), _get_hashSize__tftcho($this) / 2 | 0);
      var probeDistance = 0;
      while (true) {
        var index = $this.hashArray_1[hash_0];
        if (index <= 0) {
          if ($this.length_1 >= _get_capacity__a9k9f3($this)) {
            ensureExtraCapacity($this, 1);
            continue retry;
          }
          var _unary__edvuaz = $this.length_1;
          $this.length_1 = _unary__edvuaz + 1 | 0;
          var putIndex = _unary__edvuaz;
          $this.keysArray_1[putIndex] = key;
          $this.presenceArray_1[putIndex] = hash_0;
          $this.hashArray_1[hash_0] = putIndex + 1 | 0;
          $this._size_1 = $this._size_1 + 1 | 0;
          registerModification($this);
          if (probeDistance > $this.maxProbeDistance_1)
            $this.maxProbeDistance_1 = probeDistance;
          return putIndex;
        }
        if (equals($this.keysArray_1[index - 1 | 0], key)) {
          return -index | 0;
        }
        probeDistance = probeDistance + 1 | 0;
        if (probeDistance > tentativeMaxProbeDistance) {
          rehash($this, imul(_get_hashSize__tftcho($this), 2));
          continue retry;
        }
        var _unary__edvuaz_0 = hash_0;
        hash_0 = _unary__edvuaz_0 - 1 | 0;
        if (_unary__edvuaz_0 === 0)
          hash_0 = _get_hashSize__tftcho($this) - 1 | 0;
      }
    }
  }
  function contentEquals($this, other) {
    return $this._size_1 === other.get_size_woubt6_k$() && $this.containsAllEntries_m9iqdx_k$(other.get_entries_p20ztl_k$());
  }
  function Companion_1() {
    this.MAGIC_1 = -1640531527;
    this.INITIAL_CAPACITY_1 = 8;
    this.INITIAL_MAX_PROBE_DISTANCE_1 = 2;
    this.TOMBSTONE_1 = -1;
  }
  var Companion_instance_1;
  function Companion_getInstance_1() {
    return Companion_instance_1;
  }
  function Itr(map) {
    this.map_1 = map;
    this.index_1 = 0;
    this.lastIndex_1 = -1;
    this.expectedModCount_1 = this.map_1.modCount_1;
    this.initNext_evzkid_k$();
  }
  protoOf(Itr).initNext_evzkid_k$ = function () {
    while (this.index_1 < this.map_1.length_1 && this.map_1.presenceArray_1[this.index_1] < 0) {
      this.index_1 = this.index_1 + 1 | 0;
    }
  };
  protoOf(Itr).hasNext_bitz1p_k$ = function () {
    return this.index_1 < this.map_1.length_1;
  };
  protoOf(Itr).checkForComodification_o4dljl_k$ = function () {
    if (!(this.map_1.modCount_1 === this.expectedModCount_1))
      throw ConcurrentModificationException_init_$Create$();
  };
  function ValuesItr(map) {
    Itr.call(this, map);
  }
  protoOf(ValuesItr).next_20eer_k$ = function () {
    this.checkForComodification_o4dljl_k$();
    if (this.index_1 >= this.map_1.length_1)
      throw NoSuchElementException_init_$Create$();
    var tmp = this;
    var _unary__edvuaz = this.index_1;
    this.index_1 = _unary__edvuaz + 1 | 0;
    tmp.lastIndex_1 = _unary__edvuaz;
    var result = ensureNotNull(this.map_1.valuesArray_1)[this.lastIndex_1];
    this.initNext_evzkid_k$();
    return result;
  };
  function EntriesItr(map) {
    Itr.call(this, map);
  }
  protoOf(EntriesItr).next_20eer_k$ = function () {
    this.checkForComodification_o4dljl_k$();
    if (this.index_1 >= this.map_1.length_1)
      throw NoSuchElementException_init_$Create$();
    var tmp = this;
    var _unary__edvuaz = this.index_1;
    this.index_1 = _unary__edvuaz + 1 | 0;
    tmp.lastIndex_1 = _unary__edvuaz;
    var result = new EntryRef(this.map_1, this.lastIndex_1);
    this.initNext_evzkid_k$();
    return result;
  };
  protoOf(EntriesItr).nextHashCode_b13whm_k$ = function () {
    if (this.index_1 >= this.map_1.length_1)
      throw NoSuchElementException_init_$Create$();
    var tmp = this;
    var _unary__edvuaz = this.index_1;
    this.index_1 = _unary__edvuaz + 1 | 0;
    tmp.lastIndex_1 = _unary__edvuaz;
    // Inline function 'kotlin.hashCode' call
    var tmp0_safe_receiver = this.map_1.keysArray_1[this.lastIndex_1];
    var tmp1_elvis_lhs = tmp0_safe_receiver == null ? null : hashCode(tmp0_safe_receiver);
    var tmp_0 = tmp1_elvis_lhs == null ? 0 : tmp1_elvis_lhs;
    // Inline function 'kotlin.hashCode' call
    var tmp0_safe_receiver_0 = ensureNotNull(this.map_1.valuesArray_1)[this.lastIndex_1];
    var tmp1_elvis_lhs_0 = tmp0_safe_receiver_0 == null ? null : hashCode(tmp0_safe_receiver_0);
    var result = tmp_0 ^ (tmp1_elvis_lhs_0 == null ? 0 : tmp1_elvis_lhs_0);
    this.initNext_evzkid_k$();
    return result;
  };
  protoOf(EntriesItr).nextAppendString_konuli_k$ = function (sb) {
    if (this.index_1 >= this.map_1.length_1)
      throw NoSuchElementException_init_$Create$();
    var tmp = this;
    var _unary__edvuaz = this.index_1;
    this.index_1 = _unary__edvuaz + 1 | 0;
    tmp.lastIndex_1 = _unary__edvuaz;
    var key = this.map_1.keysArray_1[this.lastIndex_1];
    if (equals(key, this.map_1))
      sb.append_22ad7x_k$('(this Map)');
    else
      sb.append_t8pm91_k$(key);
    sb.append_58al37_k$(_Char___init__impl__6a9atx(61));
    var value = ensureNotNull(this.map_1.valuesArray_1)[this.lastIndex_1];
    if (equals(value, this.map_1))
      sb.append_22ad7x_k$('(this Map)');
    else
      sb.append_t8pm91_k$(value);
    this.initNext_evzkid_k$();
  };
  function EntryRef(map, index) {
    this.map_1 = map;
    this.index_1 = index;
    this.expectedModCount_1 = this.map_1.modCount_1;
  }
  protoOf(EntryRef).get_key_18j28a_k$ = function () {
    checkForComodification(this);
    return this.map_1.keysArray_1[this.index_1];
  };
  protoOf(EntryRef).get_value_j01efc_k$ = function () {
    checkForComodification(this);
    return ensureNotNull(this.map_1.valuesArray_1)[this.index_1];
  };
  protoOf(EntryRef).equals = function (other) {
    var tmp;
    var tmp_0;
    if (!(other == null) ? isInterface(other, Entry) : false) {
      tmp_0 = equals(other.get_key_18j28a_k$(), this.get_key_18j28a_k$());
    } else {
      tmp_0 = false;
    }
    if (tmp_0) {
      tmp = equals(other.get_value_j01efc_k$(), this.get_value_j01efc_k$());
    } else {
      tmp = false;
    }
    return tmp;
  };
  protoOf(EntryRef).hashCode = function () {
    // Inline function 'kotlin.hashCode' call
    var tmp0_safe_receiver = this.get_key_18j28a_k$();
    var tmp1_elvis_lhs = tmp0_safe_receiver == null ? null : hashCode(tmp0_safe_receiver);
    var tmp = tmp1_elvis_lhs == null ? 0 : tmp1_elvis_lhs;
    // Inline function 'kotlin.hashCode' call
    var tmp0_safe_receiver_0 = this.get_value_j01efc_k$();
    var tmp1_elvis_lhs_0 = tmp0_safe_receiver_0 == null ? null : hashCode(tmp0_safe_receiver_0);
    return tmp ^ (tmp1_elvis_lhs_0 == null ? 0 : tmp1_elvis_lhs_0);
  };
  protoOf(EntryRef).toString = function () {
    return toString_0(this.get_key_18j28a_k$()) + '=' + toString_0(this.get_value_j01efc_k$());
  };
  function InternalHashMap(keysArray, valuesArray, presenceArray, hashArray, maxProbeDistance, length) {
    this.keysArray_1 = keysArray;
    this.valuesArray_1 = valuesArray;
    this.presenceArray_1 = presenceArray;
    this.hashArray_1 = hashArray;
    this.maxProbeDistance_1 = maxProbeDistance;
    this.length_1 = length;
    this.hashShift_1 = computeShift(Companion_instance_1, _get_hashSize__tftcho(this));
    this.modCount_1 = 0;
    this._size_1 = 0;
    this.isReadOnly_1 = false;
  }
  protoOf(InternalHashMap).get_size_woubt6_k$ = function () {
    return this._size_1;
  };
  protoOf(InternalHashMap).containsValue_yf2ykl_k$ = function (value) {
    return findValue(this, value) >= 0;
  };
  protoOf(InternalHashMap).get_wei43m_k$ = function (key) {
    var index = findKey(this, key);
    if (index < 0)
      return null;
    return ensureNotNull(this.valuesArray_1)[index];
  };
  protoOf(InternalHashMap).contains_vbgn2f_k$ = function (key) {
    return findKey(this, key) >= 0;
  };
  protoOf(InternalHashMap).put_4fpzoq_k$ = function (key, value) {
    var index = addKey(this, key);
    var valuesArray = allocateValuesArray(this);
    if (index < 0) {
      var oldValue = valuesArray[(-index | 0) - 1 | 0];
      valuesArray[(-index | 0) - 1 | 0] = value;
      return oldValue;
    } else {
      valuesArray[index] = value;
      return null;
    }
  };
  protoOf(InternalHashMap).equals = function (other) {
    var tmp;
    if (other === this) {
      tmp = true;
    } else {
      var tmp_0;
      if (!(other == null) ? isInterface(other, KtMap) : false) {
        tmp_0 = contentEquals(this, other);
      } else {
        tmp_0 = false;
      }
      tmp = tmp_0;
    }
    return tmp;
  };
  protoOf(InternalHashMap).hashCode = function () {
    var result = 0;
    var it = this.entriesIterator_or017i_k$();
    while (it.hasNext_bitz1p_k$()) {
      result = result + it.nextHashCode_b13whm_k$() | 0;
    }
    return result;
  };
  protoOf(InternalHashMap).toString = function () {
    var sb = StringBuilder_init_$Create$(2 + imul(this._size_1, 3) | 0);
    sb.append_22ad7x_k$('{');
    var i = 0;
    var it = this.entriesIterator_or017i_k$();
    while (it.hasNext_bitz1p_k$()) {
      if (i > 0) {
        sb.append_22ad7x_k$(', ');
      }
      it.nextAppendString_konuli_k$(sb);
      i = i + 1 | 0;
    }
    sb.append_22ad7x_k$('}');
    return sb.toString();
  };
  protoOf(InternalHashMap).checkIsMutable_h5js84_k$ = function () {
    if (this.isReadOnly_1)
      throw UnsupportedOperationException_init_$Create$();
  };
  protoOf(InternalHashMap).containsEntry_jg6xfi_k$ = function (entry) {
    var index = findKey(this, entry.get_key_18j28a_k$());
    if (index < 0)
      return false;
    return equals(ensureNotNull(this.valuesArray_1)[index], entry.get_value_j01efc_k$());
  };
  protoOf(InternalHashMap).containsOtherEntry_yvdc55_k$ = function (entry) {
    return this.containsEntry_jg6xfi_k$(isInterface(entry, Entry) ? entry : THROW_CCE());
  };
  protoOf(InternalHashMap).valuesIterator_3ptos0_k$ = function () {
    return new ValuesItr(this);
  };
  protoOf(InternalHashMap).entriesIterator_or017i_k$ = function () {
    return new EntriesItr(this);
  };
  function InternalMap() {
  }
  function LinkedHashMap_init_$Init$($this) {
    HashMap_init_$Init$_0($this);
    LinkedHashMap.call($this);
    return $this;
  }
  function LinkedHashMap_init_$Create$() {
    return LinkedHashMap_init_$Init$(objectCreate(protoOf(LinkedHashMap)));
  }
  function LinkedHashMap() {
  }
  function Exception_init_$Init$($this) {
    extendThrowable($this);
    Exception.call($this);
    return $this;
  }
  function Exception_init_$Create$() {
    var tmp = Exception_init_$Init$(objectCreate(protoOf(Exception)));
    captureStack(tmp, Exception_init_$Create$);
    return tmp;
  }
  function Exception_init_$Init$_0(message, $this) {
    extendThrowable($this, message);
    Exception.call($this);
    return $this;
  }
  function Exception_init_$Create$_0(message) {
    var tmp = Exception_init_$Init$_0(message, objectCreate(protoOf(Exception)));
    captureStack(tmp, Exception_init_$Create$_0);
    return tmp;
  }
  function Exception() {
    captureStack(this, Exception);
  }
  function IllegalArgumentException_init_$Init$($this) {
    RuntimeException_init_$Init$($this);
    IllegalArgumentException.call($this);
    return $this;
  }
  function IllegalArgumentException_init_$Create$() {
    var tmp = IllegalArgumentException_init_$Init$(objectCreate(protoOf(IllegalArgumentException)));
    captureStack(tmp, IllegalArgumentException_init_$Create$);
    return tmp;
  }
  function IllegalArgumentException_init_$Init$_0(message, $this) {
    RuntimeException_init_$Init$_0(message, $this);
    IllegalArgumentException.call($this);
    return $this;
  }
  function IllegalArgumentException_init_$Create$_0(message) {
    var tmp = IllegalArgumentException_init_$Init$_0(message, objectCreate(protoOf(IllegalArgumentException)));
    captureStack(tmp, IllegalArgumentException_init_$Create$_0);
    return tmp;
  }
  function IllegalArgumentException() {
    captureStack(this, IllegalArgumentException);
  }
  function IllegalStateException_init_$Init$($this) {
    RuntimeException_init_$Init$($this);
    IllegalStateException.call($this);
    return $this;
  }
  function IllegalStateException_init_$Create$() {
    var tmp = IllegalStateException_init_$Init$(objectCreate(protoOf(IllegalStateException)));
    captureStack(tmp, IllegalStateException_init_$Create$);
    return tmp;
  }
  function IllegalStateException_init_$Init$_0(message, $this) {
    RuntimeException_init_$Init$_0(message, $this);
    IllegalStateException.call($this);
    return $this;
  }
  function IllegalStateException_init_$Create$_0(message) {
    var tmp = IllegalStateException_init_$Init$_0(message, objectCreate(protoOf(IllegalStateException)));
    captureStack(tmp, IllegalStateException_init_$Create$_0);
    return tmp;
  }
  function IllegalStateException() {
    captureStack(this, IllegalStateException);
  }
  function UnsupportedOperationException_init_$Init$($this) {
    RuntimeException_init_$Init$($this);
    UnsupportedOperationException.call($this);
    return $this;
  }
  function UnsupportedOperationException_init_$Create$() {
    var tmp = UnsupportedOperationException_init_$Init$(objectCreate(protoOf(UnsupportedOperationException)));
    captureStack(tmp, UnsupportedOperationException_init_$Create$);
    return tmp;
  }
  function UnsupportedOperationException_init_$Init$_0(message, $this) {
    RuntimeException_init_$Init$_0(message, $this);
    UnsupportedOperationException.call($this);
    return $this;
  }
  function UnsupportedOperationException_init_$Create$_0(message) {
    var tmp = UnsupportedOperationException_init_$Init$_0(message, objectCreate(protoOf(UnsupportedOperationException)));
    captureStack(tmp, UnsupportedOperationException_init_$Create$_0);
    return tmp;
  }
  function UnsupportedOperationException() {
    captureStack(this, UnsupportedOperationException);
  }
  function RuntimeException_init_$Init$($this) {
    Exception_init_$Init$($this);
    RuntimeException.call($this);
    return $this;
  }
  function RuntimeException_init_$Create$() {
    var tmp = RuntimeException_init_$Init$(objectCreate(protoOf(RuntimeException)));
    captureStack(tmp, RuntimeException_init_$Create$);
    return tmp;
  }
  function RuntimeException_init_$Init$_0(message, $this) {
    Exception_init_$Init$_0(message, $this);
    RuntimeException.call($this);
    return $this;
  }
  function RuntimeException_init_$Create$_0(message) {
    var tmp = RuntimeException_init_$Init$_0(message, objectCreate(protoOf(RuntimeException)));
    captureStack(tmp, RuntimeException_init_$Create$_0);
    return tmp;
  }
  function RuntimeException() {
    captureStack(this, RuntimeException);
  }
  function NoSuchElementException_init_$Init$($this) {
    RuntimeException_init_$Init$($this);
    NoSuchElementException.call($this);
    return $this;
  }
  function NoSuchElementException_init_$Create$() {
    var tmp = NoSuchElementException_init_$Init$(objectCreate(protoOf(NoSuchElementException)));
    captureStack(tmp, NoSuchElementException_init_$Create$);
    return tmp;
  }
  function NoSuchElementException_init_$Init$_0(message, $this) {
    RuntimeException_init_$Init$_0(message, $this);
    NoSuchElementException.call($this);
    return $this;
  }
  function NoSuchElementException_init_$Create$_0(message) {
    var tmp = NoSuchElementException_init_$Init$_0(message, objectCreate(protoOf(NoSuchElementException)));
    captureStack(tmp, NoSuchElementException_init_$Create$_0);
    return tmp;
  }
  function NoSuchElementException() {
    captureStack(this, NoSuchElementException);
  }
  function IndexOutOfBoundsException_init_$Init$($this) {
    RuntimeException_init_$Init$($this);
    IndexOutOfBoundsException.call($this);
    return $this;
  }
  function IndexOutOfBoundsException_init_$Create$() {
    var tmp = IndexOutOfBoundsException_init_$Init$(objectCreate(protoOf(IndexOutOfBoundsException)));
    captureStack(tmp, IndexOutOfBoundsException_init_$Create$);
    return tmp;
  }
  function IndexOutOfBoundsException_init_$Init$_0(message, $this) {
    RuntimeException_init_$Init$_0(message, $this);
    IndexOutOfBoundsException.call($this);
    return $this;
  }
  function IndexOutOfBoundsException_init_$Create$_0(message) {
    var tmp = IndexOutOfBoundsException_init_$Init$_0(message, objectCreate(protoOf(IndexOutOfBoundsException)));
    captureStack(tmp, IndexOutOfBoundsException_init_$Create$_0);
    return tmp;
  }
  function IndexOutOfBoundsException() {
    captureStack(this, IndexOutOfBoundsException);
  }
  function ArithmeticException_init_$Init$($this) {
    RuntimeException_init_$Init$($this);
    ArithmeticException.call($this);
    return $this;
  }
  function ArithmeticException_init_$Create$() {
    var tmp = ArithmeticException_init_$Init$(objectCreate(protoOf(ArithmeticException)));
    captureStack(tmp, ArithmeticException_init_$Create$);
    return tmp;
  }
  function ArithmeticException_init_$Init$_0(message, $this) {
    RuntimeException_init_$Init$_0(message, $this);
    ArithmeticException.call($this);
    return $this;
  }
  function ArithmeticException_init_$Create$_0(message) {
    var tmp = ArithmeticException_init_$Init$_0(message, objectCreate(protoOf(ArithmeticException)));
    captureStack(tmp, ArithmeticException_init_$Create$_0);
    return tmp;
  }
  function ArithmeticException() {
    captureStack(this, ArithmeticException);
  }
  function ConcurrentModificationException_init_$Init$($this) {
    RuntimeException_init_$Init$($this);
    ConcurrentModificationException.call($this);
    return $this;
  }
  function ConcurrentModificationException_init_$Create$() {
    var tmp = ConcurrentModificationException_init_$Init$(objectCreate(protoOf(ConcurrentModificationException)));
    captureStack(tmp, ConcurrentModificationException_init_$Create$);
    return tmp;
  }
  function ConcurrentModificationException_init_$Init$_0(message, $this) {
    RuntimeException_init_$Init$_0(message, $this);
    ConcurrentModificationException.call($this);
    return $this;
  }
  function ConcurrentModificationException_init_$Create$_0(message) {
    var tmp = ConcurrentModificationException_init_$Init$_0(message, objectCreate(protoOf(ConcurrentModificationException)));
    captureStack(tmp, ConcurrentModificationException_init_$Create$_0);
    return tmp;
  }
  function ConcurrentModificationException() {
    captureStack(this, ConcurrentModificationException);
  }
  function NullPointerException_init_$Init$($this) {
    RuntimeException_init_$Init$($this);
    NullPointerException.call($this);
    return $this;
  }
  function NullPointerException_init_$Create$() {
    var tmp = NullPointerException_init_$Init$(objectCreate(protoOf(NullPointerException)));
    captureStack(tmp, NullPointerException_init_$Create$);
    return tmp;
  }
  function NullPointerException() {
    captureStack(this, NullPointerException);
  }
  function ClassCastException_init_$Init$($this) {
    RuntimeException_init_$Init$($this);
    ClassCastException.call($this);
    return $this;
  }
  function ClassCastException_init_$Create$() {
    var tmp = ClassCastException_init_$Init$(objectCreate(protoOf(ClassCastException)));
    captureStack(tmp, ClassCastException_init_$Create$);
    return tmp;
  }
  function ClassCastException() {
    captureStack(this, ClassCastException);
  }
  function fillFrom(src, dst) {
    var srcLen = src.length;
    var dstLen = dst.length;
    var index = 0;
    // Inline function 'kotlin.js.unsafeCast' call
    var arr = dst;
    while (index < srcLen && index < dstLen) {
      var tmp = index;
      var _unary__edvuaz = index;
      index = _unary__edvuaz + 1 | 0;
      arr[tmp] = src[_unary__edvuaz];
    }
    return dst;
  }
  function arrayCopyResize(source, newSize, defaultValue) {
    // Inline function 'kotlin.js.unsafeCast' call
    var result = source.slice(0, newSize);
    // Inline function 'kotlin.copyArrayType' call
    if (source.$type$ !== undefined) {
      result.$type$ = source.$type$;
    }
    var index = source.length;
    if (newSize > index) {
      // Inline function 'kotlin.js.asDynamic' call
      result.length = newSize;
      while (index < newSize) {
        var _unary__edvuaz = index;
        index = _unary__edvuaz + 1 | 0;
        result[_unary__edvuaz] = defaultValue;
      }
    }
    return result;
  }
  function roundToInt(_this__u8e3s4) {
    var tmp;
    if (isNaN_0(_this__u8e3s4)) {
      throw IllegalArgumentException_init_$Create$_0('Cannot round NaN value.');
    } else if (_this__u8e3s4 > 2147483647) {
      tmp = 2147483647;
    } else if (_this__u8e3s4 < -2147483648) {
      tmp = -2147483648;
    } else {
      tmp = numberToInt(Math.round(_this__u8e3s4));
    }
    return tmp;
  }
  function abs(n) {
    return n < 0 ? -n | 0 | 0 : n;
  }
  function StringBuilder_init_$Init$(capacity, $this) {
    StringBuilder_init_$Init$_0($this);
    return $this;
  }
  function StringBuilder_init_$Create$(capacity) {
    return StringBuilder_init_$Init$(capacity, objectCreate(protoOf(StringBuilder)));
  }
  function StringBuilder_init_$Init$_0($this) {
    StringBuilder.call($this, '');
    return $this;
  }
  function StringBuilder_init_$Create$_0() {
    return StringBuilder_init_$Init$_0(objectCreate(protoOf(StringBuilder)));
  }
  function StringBuilder(content) {
    this.string_1 = content;
  }
  protoOf(StringBuilder).append_58al37_k$ = function (value) {
    this.string_1 = this.string_1 + toString(value);
    return this;
  };
  protoOf(StringBuilder).append_jgojdo_k$ = function (value) {
    this.string_1 = this.string_1 + toString_0(value);
    return this;
  };
  protoOf(StringBuilder).append_t8pm91_k$ = function (value) {
    this.string_1 = this.string_1 + toString_0(value);
    return this;
  };
  protoOf(StringBuilder).append_22ad7x_k$ = function (value) {
    var tmp = this;
    var tmp_0 = this.string_1;
    tmp.string_1 = tmp_0 + (value == null ? 'null' : value);
    return this;
  };
  protoOf(StringBuilder).toString = function () {
    return this.string_1;
  };
  function AbstractCollection$toString$lambda(this$0) {
    return function (it) {
      return it === this$0 ? '(this Collection)' : toString_0(it);
    };
  }
  function AbstractCollection() {
  }
  protoOf(AbstractCollection).contains_aljjnj_k$ = function (element) {
    var tmp$ret$0;
    $l$block_0: {
      // Inline function 'kotlin.collections.any' call
      var tmp;
      if (isInterface(this, Collection)) {
        tmp = this.isEmpty_y1axqb_k$();
      } else {
        tmp = false;
      }
      if (tmp) {
        tmp$ret$0 = false;
        break $l$block_0;
      }
      var _iterator__ex2g4s = this.iterator_jk1svi_k$();
      while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
        var element_0 = _iterator__ex2g4s.next_20eer_k$();
        if (equals(element_0, element)) {
          tmp$ret$0 = true;
          break $l$block_0;
        }
      }
      tmp$ret$0 = false;
    }
    return tmp$ret$0;
  };
  protoOf(AbstractCollection).containsAll_bwkf3g_k$ = function (elements) {
    var tmp$ret$0;
    $l$block_0: {
      // Inline function 'kotlin.collections.all' call
      var tmp;
      if (isInterface(elements, Collection)) {
        tmp = elements.isEmpty_y1axqb_k$();
      } else {
        tmp = false;
      }
      if (tmp) {
        tmp$ret$0 = true;
        break $l$block_0;
      }
      var _iterator__ex2g4s = elements.iterator_jk1svi_k$();
      while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
        var element = _iterator__ex2g4s.next_20eer_k$();
        if (!this.contains_aljjnj_k$(element)) {
          tmp$ret$0 = false;
          break $l$block_0;
        }
      }
      tmp$ret$0 = true;
    }
    return tmp$ret$0;
  };
  protoOf(AbstractCollection).isEmpty_y1axqb_k$ = function () {
    return this.get_size_woubt6_k$() === 0;
  };
  protoOf(AbstractCollection).toString = function () {
    return joinToString_1(this, ', ', '[', ']', VOID, VOID, AbstractCollection$toString$lambda(this));
  };
  protoOf(AbstractCollection).toArray = function () {
    return collectionToArray(this);
  };
  function Companion_2() {
    this.maxArraySize_1 = 2147483639;
  }
  protoOf(Companion_2).checkElementIndex_s0yg86_k$ = function (index, size) {
    if (index < 0 || index >= size) {
      throw IndexOutOfBoundsException_init_$Create$_0('index: ' + index + ', size: ' + size);
    }
  };
  protoOf(Companion_2).checkPositionIndex_w4k0on_k$ = function (index, size) {
    if (index < 0 || index > size) {
      throw IndexOutOfBoundsException_init_$Create$_0('index: ' + index + ', size: ' + size);
    }
  };
  protoOf(Companion_2).checkRangeIndexes_mmy49x_k$ = function (fromIndex, toIndex, size) {
    if (fromIndex < 0 || toIndex > size) {
      throw IndexOutOfBoundsException_init_$Create$_0('fromIndex: ' + fromIndex + ', toIndex: ' + toIndex + ', size: ' + size);
    }
    if (fromIndex > toIndex) {
      throw IllegalArgumentException_init_$Create$_0('fromIndex: ' + fromIndex + ' > toIndex: ' + toIndex);
    }
  };
  protoOf(Companion_2).newCapacity_k5ozfy_k$ = function (oldCapacity, minCapacity) {
    var newCapacity = oldCapacity + (oldCapacity >> 1) | 0;
    if ((newCapacity - minCapacity | 0) < 0)
      newCapacity = minCapacity;
    if ((newCapacity - 2147483639 | 0) > 0)
      newCapacity = minCapacity > 2147483639 ? 2147483647 : 2147483639;
    return newCapacity;
  };
  protoOf(Companion_2).orderedHashCode_srkix_k$ = function (c) {
    var hashCode_0 = 1;
    var _iterator__ex2g4s = c.iterator_jk1svi_k$();
    while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
      var e = _iterator__ex2g4s.next_20eer_k$();
      var tmp = imul(31, hashCode_0);
      var tmp1_elvis_lhs = e == null ? null : hashCode(e);
      hashCode_0 = tmp + (tmp1_elvis_lhs == null ? 0 : tmp1_elvis_lhs) | 0;
    }
    return hashCode_0;
  };
  protoOf(Companion_2).orderedEquals_jt170c_k$ = function (c, other) {
    if (!(c.get_size_woubt6_k$() === other.get_size_woubt6_k$()))
      return false;
    var otherIterator = other.iterator_jk1svi_k$();
    var _iterator__ex2g4s = c.iterator_jk1svi_k$();
    while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
      var elem = _iterator__ex2g4s.next_20eer_k$();
      var elemOther = otherIterator.next_20eer_k$();
      if (!equals(elem, elemOther)) {
        return false;
      }
    }
    return true;
  };
  var Companion_instance_2;
  function Companion_getInstance_2() {
    return Companion_instance_2;
  }
  function AbstractMap$values$1$iterator$1($entryIterator) {
    this.$entryIterator_1 = $entryIterator;
  }
  protoOf(AbstractMap$values$1$iterator$1).hasNext_bitz1p_k$ = function () {
    return this.$entryIterator_1.hasNext_bitz1p_k$();
  };
  protoOf(AbstractMap$values$1$iterator$1).next_20eer_k$ = function () {
    return this.$entryIterator_1.next_20eer_k$().get_value_j01efc_k$();
  };
  function toString_2($this, entry) {
    return toString_3($this, entry.get_key_18j28a_k$()) + '=' + toString_3($this, entry.get_value_j01efc_k$());
  }
  function toString_3($this, o) {
    return o === $this ? '(this Map)' : toString_0(o);
  }
  function implFindEntry($this, key) {
    var tmp0 = $this.get_entries_p20ztl_k$();
    var tmp$ret$1;
    $l$block: {
      // Inline function 'kotlin.collections.firstOrNull' call
      var _iterator__ex2g4s = tmp0.iterator_jk1svi_k$();
      while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
        var element = _iterator__ex2g4s.next_20eer_k$();
        if (equals(element.get_key_18j28a_k$(), key)) {
          tmp$ret$1 = element;
          break $l$block;
        }
      }
      tmp$ret$1 = null;
    }
    return tmp$ret$1;
  }
  function Companion_3() {
  }
  var Companion_instance_3;
  function Companion_getInstance_3() {
    return Companion_instance_3;
  }
  function AbstractMap$toString$lambda(this$0) {
    return function (it) {
      return toString_2(this$0, it);
    };
  }
  function AbstractMap$values$1(this$0) {
    this.this$0__1 = this$0;
    AbstractCollection.call(this);
  }
  protoOf(AbstractMap$values$1).contains_m22g8e_k$ = function (element) {
    return this.this$0__1.containsValue_yf2ykl_k$(element);
  };
  protoOf(AbstractMap$values$1).contains_aljjnj_k$ = function (element) {
    if (!(element == null ? true : !(element == null)))
      return false;
    return this.contains_m22g8e_k$((element == null ? true : !(element == null)) ? element : THROW_CCE());
  };
  protoOf(AbstractMap$values$1).iterator_jk1svi_k$ = function () {
    var entryIterator = this.this$0__1.get_entries_p20ztl_k$().iterator_jk1svi_k$();
    return new AbstractMap$values$1$iterator$1(entryIterator);
  };
  protoOf(AbstractMap$values$1).get_size_woubt6_k$ = function () {
    return this.this$0__1.get_size_woubt6_k$();
  };
  function AbstractMap() {
    this._keys_1 = null;
    this._values_1 = null;
  }
  protoOf(AbstractMap).containsKey_aw81wo_k$ = function (key) {
    return !(implFindEntry(this, key) == null);
  };
  protoOf(AbstractMap).containsValue_yf2ykl_k$ = function (value) {
    var tmp0 = this.get_entries_p20ztl_k$();
    var tmp$ret$0;
    $l$block_0: {
      // Inline function 'kotlin.collections.any' call
      var tmp;
      if (isInterface(tmp0, Collection)) {
        tmp = tmp0.isEmpty_y1axqb_k$();
      } else {
        tmp = false;
      }
      if (tmp) {
        tmp$ret$0 = false;
        break $l$block_0;
      }
      var _iterator__ex2g4s = tmp0.iterator_jk1svi_k$();
      while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
        var element = _iterator__ex2g4s.next_20eer_k$();
        if (equals(element.get_value_j01efc_k$(), value)) {
          tmp$ret$0 = true;
          break $l$block_0;
        }
      }
      tmp$ret$0 = false;
    }
    return tmp$ret$0;
  };
  protoOf(AbstractMap).containsEntry_50dpfo_k$ = function (entry) {
    if (!(!(entry == null) ? isInterface(entry, Entry) : false))
      return false;
    var key = entry.get_key_18j28a_k$();
    var value = entry.get_value_j01efc_k$();
    // Inline function 'kotlin.collections.get' call
    var ourValue = (isInterface(this, KtMap) ? this : THROW_CCE()).get_wei43m_k$(key);
    if (!equals(value, ourValue)) {
      return false;
    }
    var tmp;
    if (ourValue == null) {
      // Inline function 'kotlin.collections.containsKey' call
      tmp = !(isInterface(this, KtMap) ? this : THROW_CCE()).containsKey_aw81wo_k$(key);
    } else {
      tmp = false;
    }
    if (tmp) {
      return false;
    }
    return true;
  };
  protoOf(AbstractMap).equals = function (other) {
    if (other === this)
      return true;
    if (!(!(other == null) ? isInterface(other, KtMap) : false))
      return false;
    if (!(this.get_size_woubt6_k$() === other.get_size_woubt6_k$()))
      return false;
    var tmp0 = other.get_entries_p20ztl_k$();
    var tmp$ret$0;
    $l$block_0: {
      // Inline function 'kotlin.collections.all' call
      var tmp;
      if (isInterface(tmp0, Collection)) {
        tmp = tmp0.isEmpty_y1axqb_k$();
      } else {
        tmp = false;
      }
      if (tmp) {
        tmp$ret$0 = true;
        break $l$block_0;
      }
      var _iterator__ex2g4s = tmp0.iterator_jk1svi_k$();
      while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
        var element = _iterator__ex2g4s.next_20eer_k$();
        if (!this.containsEntry_50dpfo_k$(element)) {
          tmp$ret$0 = false;
          break $l$block_0;
        }
      }
      tmp$ret$0 = true;
    }
    return tmp$ret$0;
  };
  protoOf(AbstractMap).get_wei43m_k$ = function (key) {
    var tmp0_safe_receiver = implFindEntry(this, key);
    return tmp0_safe_receiver == null ? null : tmp0_safe_receiver.get_value_j01efc_k$();
  };
  protoOf(AbstractMap).hashCode = function () {
    return hashCode(this.get_entries_p20ztl_k$());
  };
  protoOf(AbstractMap).get_size_woubt6_k$ = function () {
    return this.get_entries_p20ztl_k$().get_size_woubt6_k$();
  };
  protoOf(AbstractMap).toString = function () {
    var tmp = this.get_entries_p20ztl_k$();
    return joinToString_1(tmp, ', ', '{', '}', VOID, VOID, AbstractMap$toString$lambda(this));
  };
  protoOf(AbstractMap).get_values_ksazhn_k$ = function () {
    if (this._values_1 == null) {
      var tmp = this;
      tmp._values_1 = new AbstractMap$values$1(this);
    }
    return ensureNotNull(this._values_1);
  };
  function Companion_4() {
  }
  protoOf(Companion_4).unorderedHashCode_8c2ypq_k$ = function (c) {
    var hashCode_0 = 0;
    var _iterator__ex2g4s = c.iterator_jk1svi_k$();
    while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
      var element = _iterator__ex2g4s.next_20eer_k$();
      var tmp = hashCode_0;
      var tmp1_elvis_lhs = element == null ? null : hashCode(element);
      hashCode_0 = tmp + (tmp1_elvis_lhs == null ? 0 : tmp1_elvis_lhs) | 0;
    }
    return hashCode_0;
  };
  protoOf(Companion_4).setEquals_mjzluv_k$ = function (c, other) {
    if (!(c.get_size_woubt6_k$() === other.get_size_woubt6_k$()))
      return false;
    return c.containsAll_bwkf3g_k$(other);
  };
  var Companion_instance_4;
  function Companion_getInstance_4() {
    return Companion_instance_4;
  }
  function collectionToArrayCommonImpl(collection) {
    if (collection.isEmpty_y1axqb_k$()) {
      // Inline function 'kotlin.emptyArray' call
      return [];
    }
    // Inline function 'kotlin.arrayOfNulls' call
    var size = collection.get_size_woubt6_k$();
    var destination = Array(size);
    var iterator = collection.iterator_jk1svi_k$();
    var index = 0;
    while (iterator.hasNext_bitz1p_k$()) {
      var _unary__edvuaz = index;
      index = _unary__edvuaz + 1 | 0;
      destination[_unary__edvuaz] = iterator.next_20eer_k$();
    }
    return destination;
  }
  function listOf_0(elements) {
    return elements.length > 0 ? asList(elements) : emptyList();
  }
  function get_lastIndex_1(_this__u8e3s4) {
    return _this__u8e3s4.get_size_woubt6_k$() - 1 | 0;
  }
  function emptyList() {
    return EmptyList_getInstance();
  }
  function optimizeReadOnlyList(_this__u8e3s4) {
    switch (_this__u8e3s4.get_size_woubt6_k$()) {
      case 0:
        return emptyList();
      case 1:
        return listOf(_this__u8e3s4.get_c1px32_k$(0));
      default:
        return _this__u8e3s4;
    }
  }
  function EmptyIterator() {
  }
  protoOf(EmptyIterator).hasNext_bitz1p_k$ = function () {
    return false;
  };
  protoOf(EmptyIterator).next_20eer_k$ = function () {
    throw NoSuchElementException_init_$Create$();
  };
  var EmptyIterator_instance;
  function EmptyIterator_getInstance() {
    return EmptyIterator_instance;
  }
  function EmptyList() {
    EmptyList_instance = this;
    this.serialVersionUID_1 = new Long(-1478467534, -1720727600);
  }
  protoOf(EmptyList).equals = function (other) {
    var tmp;
    if (!(other == null) ? isInterface(other, KtList) : false) {
      tmp = other.isEmpty_y1axqb_k$();
    } else {
      tmp = false;
    }
    return tmp;
  };
  protoOf(EmptyList).hashCode = function () {
    return 1;
  };
  protoOf(EmptyList).toString = function () {
    return '[]';
  };
  protoOf(EmptyList).get_size_woubt6_k$ = function () {
    return 0;
  };
  protoOf(EmptyList).isEmpty_y1axqb_k$ = function () {
    return true;
  };
  protoOf(EmptyList).contains_a7ux40_k$ = function (element) {
    return false;
  };
  protoOf(EmptyList).contains_aljjnj_k$ = function (element) {
    if (!false)
      return false;
    var tmp;
    if (false) {
      tmp = element;
    } else {
      tmp = THROW_CCE();
    }
    return this.contains_a7ux40_k$(tmp);
  };
  protoOf(EmptyList).get_c1px32_k$ = function (index) {
    throw IndexOutOfBoundsException_init_$Create$_0("Empty list doesn't contain element at index " + index + '.');
  };
  protoOf(EmptyList).iterator_jk1svi_k$ = function () {
    return EmptyIterator_instance;
  };
  var EmptyList_instance;
  function EmptyList_getInstance() {
    if (EmptyList_instance == null)
      new EmptyList();
    return EmptyList_instance;
  }
  function arrayListOf(elements) {
    return elements.length === 0 ? ArrayList_init_$Create$() : ArrayList_init_$Create$_1(new ArrayAsCollection(elements, true));
  }
  function throwCountOverflow() {
    throw ArithmeticException_init_$Create$_0('Count overflow has happened.');
  }
  function ArrayAsCollection(values, isVarargs) {
    this.values_1 = values;
    this.isVarargs_1 = isVarargs;
  }
  protoOf(ArrayAsCollection).get_size_woubt6_k$ = function () {
    return this.values_1.length;
  };
  protoOf(ArrayAsCollection).isEmpty_y1axqb_k$ = function () {
    // Inline function 'kotlin.collections.isEmpty' call
    return this.values_1.length === 0;
  };
  protoOf(ArrayAsCollection).iterator_jk1svi_k$ = function () {
    return arrayIterator(this.values_1);
  };
  function collectionSizeOrDefault(_this__u8e3s4, default_0) {
    var tmp;
    if (isInterface(_this__u8e3s4, Collection)) {
      tmp = _this__u8e3s4.get_size_woubt6_k$();
    } else {
      tmp = default_0;
    }
    return tmp;
  }
  function IntIterator() {
  }
  protoOf(IntIterator).next_20eer_k$ = function () {
    return this.nextInt_ujorgc_k$();
  };
  function generateSequence(seed, nextFunction) {
    var tmp;
    if (seed == null) {
      tmp = EmptySequence_instance;
    } else {
      tmp = new GeneratorSequence(generateSequence$lambda(seed), nextFunction);
    }
    return tmp;
  }
  function TransformingSequence$iterator$1(this$0) {
    this.this$0__1 = this$0;
    this.iterator_1 = this$0.sequence_1.iterator_jk1svi_k$();
  }
  protoOf(TransformingSequence$iterator$1).next_20eer_k$ = function () {
    return this.this$0__1.transformer_1(this.iterator_1.next_20eer_k$());
  };
  protoOf(TransformingSequence$iterator$1).hasNext_bitz1p_k$ = function () {
    return this.iterator_1.hasNext_bitz1p_k$();
  };
  function TransformingSequence(sequence, transformer) {
    this.sequence_1 = sequence;
    this.transformer_1 = transformer;
  }
  protoOf(TransformingSequence).iterator_jk1svi_k$ = function () {
    return new TransformingSequence$iterator$1(this);
  };
  function calcNext($this) {
    if ($this.iterator_1.hasNext_bitz1p_k$()) {
      var item = $this.iterator_1.next_20eer_k$();
      if ($this.this$0__1.predicate_1(item)) {
        $this.nextState_1 = 1;
        $this.nextItem_1 = item;
        return Unit_instance;
      }
    }
    $this.nextState_1 = 0;
  }
  function TakeWhileSequence$iterator$1(this$0) {
    this.this$0__1 = this$0;
    this.iterator_1 = this$0.sequence_1.iterator_jk1svi_k$();
    this.nextState_1 = -1;
    this.nextItem_1 = null;
  }
  protoOf(TakeWhileSequence$iterator$1).next_20eer_k$ = function () {
    if (this.nextState_1 === -1) {
      calcNext(this);
    }
    if (this.nextState_1 === 0)
      throw NoSuchElementException_init_$Create$();
    var tmp = this.nextItem_1;
    var result = (tmp == null ? true : !(tmp == null)) ? tmp : THROW_CCE();
    this.nextItem_1 = null;
    this.nextState_1 = -1;
    return result;
  };
  protoOf(TakeWhileSequence$iterator$1).hasNext_bitz1p_k$ = function () {
    if (this.nextState_1 === -1) {
      calcNext(this);
    }
    return this.nextState_1 === 1;
  };
  function TakeWhileSequence(sequence, predicate) {
    this.sequence_1 = sequence;
    this.predicate_1 = predicate;
  }
  protoOf(TakeWhileSequence).iterator_jk1svi_k$ = function () {
    return new TakeWhileSequence$iterator$1(this);
  };
  function EmptySequence() {
  }
  protoOf(EmptySequence).iterator_jk1svi_k$ = function () {
    return EmptyIterator_instance;
  };
  var EmptySequence_instance;
  function EmptySequence_getInstance() {
    return EmptySequence_instance;
  }
  function calcNext_0($this) {
    $this.nextItem_1 = $this.nextState_1 === -2 ? $this.this$0__1.getInitialValue_1() : $this.this$0__1.getNextValue_1(ensureNotNull($this.nextItem_1));
    $this.nextState_1 = $this.nextItem_1 == null ? 0 : 1;
  }
  function GeneratorSequence$iterator$1(this$0) {
    this.this$0__1 = this$0;
    this.nextItem_1 = null;
    this.nextState_1 = -2;
  }
  protoOf(GeneratorSequence$iterator$1).next_20eer_k$ = function () {
    if (this.nextState_1 < 0) {
      calcNext_0(this);
    }
    if (this.nextState_1 === 0)
      throw NoSuchElementException_init_$Create$();
    var tmp = this.nextItem_1;
    var result = !(tmp == null) ? tmp : THROW_CCE();
    this.nextState_1 = -1;
    return result;
  };
  protoOf(GeneratorSequence$iterator$1).hasNext_bitz1p_k$ = function () {
    if (this.nextState_1 < 0) {
      calcNext_0(this);
    }
    return this.nextState_1 === 1;
  };
  function GeneratorSequence(getInitialValue, getNextValue) {
    this.getInitialValue_1 = getInitialValue;
    this.getNextValue_1 = getNextValue;
  }
  protoOf(GeneratorSequence).iterator_jk1svi_k$ = function () {
    return new GeneratorSequence$iterator$1(this);
  };
  function generateSequence$lambda($seed) {
    return function () {
      return $seed;
    };
  }
  function naturalOrder() {
    var tmp = NaturalOrderComparator_instance;
    return isInterface(tmp, Comparator) ? tmp : THROW_CCE();
  }
  function NaturalOrderComparator() {
  }
  protoOf(NaturalOrderComparator).compare_ftmrut_k$ = function (a, b) {
    return compareTo(a, b);
  };
  protoOf(NaturalOrderComparator).compare = function (a, b) {
    var tmp = (!(a == null) ? isComparable(a) : false) ? a : THROW_CCE();
    return this.compare_ftmrut_k$(tmp, (!(b == null) ? isComparable(b) : false) ? b : THROW_CCE());
  };
  var NaturalOrderComparator_instance;
  function NaturalOrderComparator_getInstance() {
    return NaturalOrderComparator_instance;
  }
  function compareValues(a, b) {
    if (a === b)
      return 0;
    if (a == null)
      return -1;
    if (b == null)
      return 1;
    return compareTo((!(a == null) ? isComparable(a) : false) ? a : THROW_CCE(), b);
  }
  function getProgressionLastElement(start, end, step) {
    var tmp;
    if (step > 0) {
      tmp = start >= end ? end : end - differenceModulo(end, start, step) | 0;
    } else if (step < 0) {
      tmp = start <= end ? end : end + differenceModulo(start, end, -step | 0) | 0;
    } else {
      throw IllegalArgumentException_init_$Create$_0('Step is zero.');
    }
    return tmp;
  }
  function differenceModulo(a, b, c) {
    return mod(mod(a, c) - mod(b, c) | 0, c);
  }
  function mod(a, b) {
    var mod = a % b | 0;
    return mod >= 0 ? mod : mod + b | 0;
  }
  function Companion_5() {
    Companion_instance_5 = this;
    this.EMPTY_1 = new IntRange(1, 0);
  }
  var Companion_instance_5;
  function Companion_getInstance_5() {
    if (Companion_instance_5 == null)
      new Companion_5();
    return Companion_instance_5;
  }
  function IntRange(start, endInclusive) {
    Companion_getInstance_5();
    IntProgression.call(this, start, endInclusive, 1);
  }
  protoOf(IntRange).isEmpty_y1axqb_k$ = function () {
    return this.first_1 > this.last_1;
  };
  protoOf(IntRange).equals = function (other) {
    var tmp;
    if (other instanceof IntRange) {
      tmp = this.isEmpty_y1axqb_k$() && other.isEmpty_y1axqb_k$() || (this.first_1 === other.first_1 && this.last_1 === other.last_1);
    } else {
      tmp = false;
    }
    return tmp;
  };
  protoOf(IntRange).hashCode = function () {
    return this.isEmpty_y1axqb_k$() ? -1 : imul(31, this.first_1) + this.last_1 | 0;
  };
  protoOf(IntRange).toString = function () {
    return '' + this.first_1 + '..' + this.last_1;
  };
  function IntProgressionIterator(first, last, step) {
    IntIterator.call(this);
    this.step_1 = step;
    this.finalElement_1 = last;
    this.hasNext_1 = this.step_1 > 0 ? first <= last : first >= last;
    this.next_1 = this.hasNext_1 ? first : this.finalElement_1;
  }
  protoOf(IntProgressionIterator).hasNext_bitz1p_k$ = function () {
    return this.hasNext_1;
  };
  protoOf(IntProgressionIterator).nextInt_ujorgc_k$ = function () {
    var value = this.next_1;
    if (value === this.finalElement_1) {
      if (!this.hasNext_1)
        throw NoSuchElementException_init_$Create$();
      this.hasNext_1 = false;
    } else {
      this.next_1 = this.next_1 + this.step_1 | 0;
    }
    return value;
  };
  function Companion_6() {
  }
  var Companion_instance_6;
  function Companion_getInstance_6() {
    return Companion_instance_6;
  }
  function IntProgression(start, endInclusive, step) {
    if (step === 0)
      throw IllegalArgumentException_init_$Create$_0('Step must be non-zero.');
    if (step === -2147483648)
      throw IllegalArgumentException_init_$Create$_0('Step must be greater than Int.MIN_VALUE to avoid overflow on negation.');
    this.first_1 = start;
    this.last_1 = getProgressionLastElement(start, endInclusive, step);
    this.step_1 = step;
  }
  protoOf(IntProgression).iterator_jk1svi_k$ = function () {
    return new IntProgressionIterator(this.first_1, this.last_1, this.step_1);
  };
  protoOf(IntProgression).isEmpty_y1axqb_k$ = function () {
    return this.step_1 > 0 ? this.first_1 > this.last_1 : this.first_1 < this.last_1;
  };
  protoOf(IntProgression).equals = function (other) {
    var tmp;
    if (other instanceof IntProgression) {
      tmp = this.isEmpty_y1axqb_k$() && other.isEmpty_y1axqb_k$() || (this.first_1 === other.first_1 && this.last_1 === other.last_1 && this.step_1 === other.step_1);
    } else {
      tmp = false;
    }
    return tmp;
  };
  protoOf(IntProgression).hashCode = function () {
    return this.isEmpty_y1axqb_k$() ? -1 : imul(31, imul(31, this.first_1) + this.last_1 | 0) + this.step_1 | 0;
  };
  protoOf(IntProgression).toString = function () {
    return this.step_1 > 0 ? '' + this.first_1 + '..' + this.last_1 + ' step ' + this.step_1 : '' + this.first_1 + ' downTo ' + this.last_1 + ' step ' + (-this.step_1 | 0);
  };
  function appendElement(_this__u8e3s4, element, transform) {
    if (!(transform == null))
      _this__u8e3s4.append_jgojdo_k$(transform(element));
    else {
      if (element == null ? true : isCharSequence(element))
        _this__u8e3s4.append_jgojdo_k$(element);
      else {
        if (element instanceof Char)
          _this__u8e3s4.append_58al37_k$(element.value_1);
        else {
          _this__u8e3s4.append_jgojdo_k$(toString_1(element));
        }
      }
    }
  }
  function Pair(first, second) {
    this.first_1 = first;
    this.second_1 = second;
  }
  protoOf(Pair).toString = function () {
    return '(' + toString_0(this.first_1) + ', ' + toString_0(this.second_1) + ')';
  };
  protoOf(Pair).component1_7eebsc_k$ = function () {
    return this.first_1;
  };
  protoOf(Pair).component2_7eebsb_k$ = function () {
    return this.second_1;
  };
  protoOf(Pair).hashCode = function () {
    var result = this.first_1 == null ? 0 : hashCode(this.first_1);
    result = imul(result, 31) + (this.second_1 == null ? 0 : hashCode(this.second_1)) | 0;
    return result;
  };
  protoOf(Pair).equals = function (other) {
    if (this === other)
      return true;
    if (!(other instanceof Pair))
      return false;
    var tmp0_other_with_cast = other instanceof Pair ? other : THROW_CCE();
    if (!equals(this.first_1, tmp0_other_with_cast.first_1))
      return false;
    if (!equals(this.second_1, tmp0_other_with_cast.second_1))
      return false;
    return true;
  };
  function to(_this__u8e3s4, that) {
    return new Pair(_this__u8e3s4, that);
  }
  function Vote(reason, hx, hy, side, eye, tail, skin, fan, conflict) {
    hx = hx === VOID ? 0.0 : hx;
    hy = hy === VOID ? 0.0 : hy;
    side = side === VOID ? 0 : side;
    eye = eye === VOID ? 0.0 : eye;
    tail = tail === VOID ? 0.0 : tail;
    skin = skin === VOID ? 0 : skin;
    fan = fan === VOID ? 0 : fan;
    conflict = conflict === VOID ? false : conflict;
    this.reason_1 = reason;
    this.hx_1 = hx;
    this.hy_1 = hy;
    this.side_1 = side;
    this.eye_1 = eye;
    this.tail_1 = tail;
    this.skin_1 = skin;
    this.fan_1 = fan;
    this.conflict_1 = conflict;
  }
  protoOf(Vote).get_known_iu810a_k$ = function () {
    return !(this.hx_1 === 0.0) || !(this.hy_1 === 0.0);
  };
  protoOf(Vote).get_turn_wov7ie_k$ = function () {
    var tmp;
    if (this.side_1 === 0) {
      tmp = null;
    } else {
      var tmp0 = (-this.side_1 | 0) * this.hy_1;
      // Inline function 'kotlin.math.atan2' call
      var x = this.side_1 * this.hx_1;
      tmp = Math.atan2(tmp0, x);
    }
    return tmp;
  };
  protoOf(Vote).copy_ygay9e_k$ = function (reason, hx, hy, side, eye, tail, skin, fan, conflict) {
    return new Vote(reason, hx, hy, side, eye, tail, skin, fan, conflict);
  };
  protoOf(Vote).copy$default_iapa8c_k$ = function (reason, hx, hy, side, eye, tail, skin, fan, conflict, $super) {
    reason = reason === VOID ? this.reason_1 : reason;
    hx = hx === VOID ? this.hx_1 : hx;
    hy = hy === VOID ? this.hy_1 : hy;
    side = side === VOID ? this.side_1 : side;
    eye = eye === VOID ? this.eye_1 : eye;
    tail = tail === VOID ? this.tail_1 : tail;
    skin = skin === VOID ? this.skin_1 : skin;
    fan = fan === VOID ? this.fan_1 : fan;
    conflict = conflict === VOID ? this.conflict_1 : conflict;
    return $super === VOID ? this.copy_ygay9e_k$(reason, hx, hy, side, eye, tail, skin, fan, conflict) : $super.copy_ygay9e_k$.call(this, reason, hx, hy, side, eye, tail, skin, fan, conflict);
  };
  protoOf(Vote).toString = function () {
    return 'Vote(reason=' + this.reason_1 + ', hx=' + this.hx_1 + ', hy=' + this.hy_1 + ', side=' + this.side_1 + ', eye=' + this.eye_1 + ', tail=' + this.tail_1 + ', skin=' + this.skin_1 + ', fan=' + this.fan_1 + ', conflict=' + this.conflict_1 + ')';
  };
  protoOf(Vote).hashCode = function () {
    var result = getStringHashCode(this.reason_1);
    result = imul(result, 31) + getNumberHashCode(this.hx_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.hy_1) | 0;
    result = imul(result, 31) + this.side_1 | 0;
    result = imul(result, 31) + getNumberHashCode(this.eye_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.tail_1) | 0;
    result = imul(result, 31) + this.skin_1 | 0;
    result = imul(result, 31) + this.fan_1 | 0;
    result = imul(result, 31) + getBooleanHashCode(this.conflict_1) | 0;
    return result;
  };
  protoOf(Vote).equals = function (other) {
    if (this === other)
      return true;
    if (!(other instanceof Vote))
      return false;
    var tmp0_other_with_cast = other instanceof Vote ? other : THROW_CCE();
    if (!(this.reason_1 === tmp0_other_with_cast.reason_1))
      return false;
    if (!equals(this.hx_1, tmp0_other_with_cast.hx_1))
      return false;
    if (!equals(this.hy_1, tmp0_other_with_cast.hy_1))
      return false;
    if (!(this.side_1 === tmp0_other_with_cast.side_1))
      return false;
    if (!equals(this.eye_1, tmp0_other_with_cast.eye_1))
      return false;
    if (!equals(this.tail_1, tmp0_other_with_cast.tail_1))
      return false;
    if (!(this.skin_1 === tmp0_other_with_cast.skin_1))
      return false;
    if (!(this.fan_1 === tmp0_other_with_cast.fan_1))
      return false;
    if (!(this.conflict_1 === tmp0_other_with_cast.conflict_1))
      return false;
    return true;
  };
  function End(tail, tip, waist, eye, offset, expansion, tapered) {
    this.tail_1 = tail;
    this.tip_1 = tip;
    this.waist_1 = waist;
    this.eye_1 = eye;
    this.offset_1 = offset;
    this.expansion_1 = expansion;
    this.tapered_1 = tapered;
  }
  protoOf(End).toString = function () {
    return 'End(tail=' + this.tail_1 + ', tip=' + this.tip_1 + ', waist=' + this.waist_1 + ', eye=' + this.eye_1 + ', offset=' + this.offset_1 + ', expansion=' + this.expansion_1 + ', tapered=' + this.tapered_1 + ')';
  };
  protoOf(End).hashCode = function () {
    var result = getNumberHashCode(this.tail_1);
    result = imul(result, 31) + getNumberHashCode(this.tip_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.waist_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.eye_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.offset_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.expansion_1) | 0;
    result = imul(result, 31) + getBooleanHashCode(this.tapered_1) | 0;
    return result;
  };
  protoOf(End).equals = function (other) {
    if (this === other)
      return true;
    if (!(other instanceof End))
      return false;
    var tmp0_other_with_cast = other instanceof End ? other : THROW_CCE();
    if (!equals(this.tail_1, tmp0_other_with_cast.tail_1))
      return false;
    if (!equals(this.tip_1, tmp0_other_with_cast.tip_1))
      return false;
    if (!equals(this.waist_1, tmp0_other_with_cast.waist_1))
      return false;
    if (!equals(this.eye_1, tmp0_other_with_cast.eye_1))
      return false;
    if (!equals(this.offset_1, tmp0_other_with_cast.offset_1))
      return false;
    if (!equals(this.expansion_1, tmp0_other_with_cast.expansion_1))
      return false;
    if (!(this.tapered_1 === tmp0_other_with_cast.tapered_1))
      return false;
    return true;
  };
  function mid($this, a) {
    // Inline function 'kotlin.collections.isEmpty' call
    if (a.length === 0)
      return 0.0;
    sort(a);
    return a[a.length / 2 | 0];
  }
  function solve$project(x0, c, s, y0, $n, lum, u, v) {
    var x = roundToInt(x0._v + c * u - s * v);
    var y = roundToInt(y0._v + s * u + c * v);
    return (0 <= x ? x < $n : false) && (0 <= y ? y < $n : false) ? lum[imul(y, $n) + x | 0] : -1.0;
  }
  function solve$assess$slot(us, l, $len, length, k) {
    return coerceIn(numberToInt((us[k] - l) * $len / length), 0, $len - 1 | 0);
  }
  function solve$assess$light(l, j, length, $len, center, widths, x0, c, s, y0, $n, lum, dir) {
    var tmp = InstancePose_instance;
    // Inline function 'kotlin.doubleArrayOf' call
    // Inline function 'kotlin.collections.map' call
    var this_0 = new Float64Array([0.24, 0.28, 0.32, 0.36, 0.4]);
    // Inline function 'kotlin.collections.mapTo' call
    var destination = ArrayList_init_$Create$_0(this_0.length);
    var inductionVariable = 0;
    var last = this_0.length;
    while (inductionVariable < last) {
      var item = this_0[inductionVariable];
      inductionVariable = inductionVariable + 1 | 0;
      var tmp$ret$1 = solve$project(x0, c, s, y0, $n, lum, l + (j + 0.5) * length / $len, center[j] + dir * widths[j] * item);
      destination.add_utx5q5_k$(tmp$ret$1);
    }
    // Inline function 'kotlin.collections.filter' call
    // Inline function 'kotlin.collections.filterTo' call
    var destination_0 = ArrayList_init_$Create$();
    var _iterator__ex2g4s = destination.iterator_jk1svi_k$();
    while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
      var element = _iterator__ex2g4s.next_20eer_k$();
      if (element >= 0) {
        destination_0.add_utx5q5_k$(element);
      }
    }
    return mid(tmp, toDoubleArray(destination_0));
  }
  function solve$assess$end$band(w, $len, i, m) {
    return mid(InstancePose_instance, copyOfRange(w, roundToInt(imul(i, $len) / 80.0), roundToInt(imul(i + m | 0, $len) / 80.0)));
  }
  function solve$assess$end$band$default(w, $len, i, m, $super) {
    m = m === VOID ? 5 : m;
    return solve$assess$end$band(w, $len, i, m);
  }
  function solve$assess$end(widths, trunk, r, l, us, $expired, pts, length, lum, $n, rings, vs, center, $len, sign) {
    var w = sign > 0 ? reversedArray(widths) : widths;
    var tmp0 = numberRangeToNumber(6, 21);
    var tmp$ret$0;
    $l$block: {
      // Inline function 'kotlin.collections.minBy' call
      var iterator = tmp0.iterator_jk1svi_k$();
      if (!iterator.hasNext_bitz1p_k$())
        throw NoSuchElementException_init_$Create$();
      var minElem = iterator.next_20eer_k$();
      if (!iterator.hasNext_bitz1p_k$()) {
        tmp$ret$0 = minElem;
        break $l$block;
      }
      var it = minElem;
      var minValue = solve$assess$end$band$default(w, $len, it);
      do {
        var e = iterator.next_20eer_k$();
        var v = solve$assess$end$band$default(w, $len, e);
        if (compareTo(minValue, v) > 0) {
          minElem = e;
          minValue = v;
        }
      }
       while (iterator.hasNext_bitz1p_k$());
      tmp$ret$0 = minElem;
    }
    var neck = tmp$ret$0;
    var waist = solve$assess$end$band$default(w, $len, neck) / trunk;
    // Inline function 'kotlin.math.max' call
    var b = neck - 4 | 0;
    var tmp$ret$3 = Math.max(2, b);
    // Inline function 'kotlin.collections.maxOf' call
    var iterator_0 = numberRangeToNumber(1, tmp$ret$3).iterator_jk1svi_k$();
    if (!iterator_0.hasNext_bitz1p_k$())
      throw NoSuchElementException_init_$Create$();
    var it_0 = iterator_0.next_20eer_k$();
    var maxValue = solve$assess$end$band(w, $len, it_0, 4);
    while (iterator_0.hasNext_bitz1p_k$()) {
      var it_1 = iterator_0.next_20eer_k$();
      var v_0 = solve$assess$end$band(w, $len, it_1, 4);
      // Inline function 'kotlin.comparisons.maxOf' call
      var a = maxValue;
      maxValue = Math.max(a, v_0);
    }
    var tip = maxValue / trunk;
    // Inline function 'kotlin.math.max' call
    var expansion = tip / Math.max(waist, 0.04);
    var tail = coerceIn_0((0.93 - waist) / 0.53, 0.0, 1.0) * 0.24 + coerceIn_0((expansion - 0.96) / 0.285, 0.0, 1.0) * 0.57 + coerceIn_0((solve$assess$end$band(w, $len, 23, 9) / trunk - waist) / 0.45, 0.0, 1.0) * 0.19;
    var eye = 0.0;
    var eyeV = 0.0;
    var edge = sign > 0 ? r : l;
    var inductionVariable = 0;
    var last = us.length - 1 | 0;
    if (inductionVariable <= last)
      $l$loop: do {
        var k = inductionVariable;
        inductionVariable = inductionVariable + 1 | 0;
        if ((k % 1024 | 0) === 0 && $expired())
          return null;
        var i = pts[k];
        var z = (edge - us[k]) * sign / length;
        if (z < 0.026 || z > 0.265 || lum[i] > 120)
          continue $l$loop;
        var x = i % $n | 0;
        var y = i / $n | 0;
        // Inline function 'kotlin.math.max' call
        var a_0 = lum[i];
        var base = Math.max(a_0, 8.0);
        var _iterator__ex2g4s = rings.iterator_jk1svi_k$();
        $l$loop_2: while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
          var _destruct__k2r9zo = _iterator__ex2g4s.next_20eer_k$();
          var d = _destruct__k2r9zo.component1_7eebsc_k$();
          var ring = _destruct__k2r9zo.component2_7eebsb_k$();
          // Inline function 'kotlin.math.min' call
          var tmp16 = Math.min(x, y);
          var tmp14 = ($n - 1 | 0) - x | 0;
          // Inline function 'kotlin.math.min' call
          var b_0 = ($n - 1 | 0) - y | 0;
          // Inline function 'kotlin.math.min' call
          var b_1 = Math.min(tmp14, b_0);
          if (Math.min(tmp16, b_1) < 2 * d)
            continue $l$loop_2;
          var total = 0.0;
          var good = 0;
          var ok = 0;
          var dark = 0;
          var quiet = 0;
          var inductionVariable_0 = 0;
          if (inductionVariable_0 <= 15)
            $l$loop_1: do {
              var b_2 = inductionVariable_0;
              inductionVariable_0 = inductionVariable_0 + 1 | 0;
              var q = lum[i + ring[0][b_2] | 0];
              var m = lum[i + ring[1][b_2] | 0];
              var o = lum[i + ring[2][b_2] | 0];
              // Inline function 'kotlin.math.max' call
              var bg = Math.max(m, o);
              if (q < 0 || bg < 0)
                continue $l$loop_1;
              var contrast = (bg - q) / (bg + q + 15);
              ok = ok + 1 | 0;
              if (q < base * 1.45 + 12) {
                dark = dark + 1 | 0;
              }
              if (contrast > 0.19 && bg - base > 13) {
                good = good + 1 | 0;
              }
              total = total + coerceIn_0(contrast / 0.61, 0.0, 1.0);
              // Inline function 'kotlin.math.min' call
              if (Math.min(m, o) > base + 11) {
                quiet = quiet + 1 | 0;
              }
            }
             while (inductionVariable_0 <= 15);
          if (ok < 9 || good < 7 || dark < 7)
            continue $l$loop_2;
          var score = (0.55 * total / ok + 0.29 * good / ok + 0.16 * quiet / ok) * (0.6 + 0.4 * ok / 16) * (0.65 + 0.35 * dark / ok);
          var rank = score * (0.74 + 0.26 * coerceIn_0((0.27 - z) / 0.116, 0.0, 1.0));
          if (rank > eye) {
            eye = rank;
            var tmp = vs[k] - center[solve$assess$slot(us, l, $len, length, k)];
            // Inline function 'kotlin.math.max' call
            var b_3 = widths[solve$assess$slot(us, l, $len, length, k)];
            eyeV = tmp / Math.max(1.0, b_3);
          }
        }
      }
       while (inductionVariable <= last);
    var tapered = waist < 0.54 && solve$assess$end$band(w, $len, 1, 6) < 0.48 * trunk && solve$assess$end$band(w, $len, 7, 6) < 0.62 * trunk && solve$assess$end$band(w, $len, 18, 8) > solve$assess$end$band(w, $len, 7, 6) * 1.26 && solve$assess$end$band(w, $len, 25, 9) > solve$assess$end$band(w, $len, 18, 8) * 1.03;
    return new End(tail, tip, waist, eye, eyeV, expansion, tapered);
  }
  function solve$assess(us, vs, length, c, s, l, x0, y0, $n, lum, r, $expired, pts, len) {
    var sizes = new Int32Array(len);
    var inductionVariable = 0;
    var last = us.length - 1 | 0;
    if (inductionVariable <= last)
      do {
        var k = inductionVariable;
        inductionVariable = inductionVariable + 1 | 0;
        var _index_0__fvwizt = solve$assess$slot(us, l, len, length, k);
        sizes[_index_0__fvwizt] = sizes[_index_0__fvwizt] + 1 | 0;
      }
       while (inductionVariable <= last);
    var tmp0 = until(3, len - 3 | 0);
    var tmp$ret$0;
    $l$block_0: {
      // Inline function 'kotlin.collections.any' call
      var tmp;
      if (isInterface(tmp0, Collection)) {
        tmp = tmp0.isEmpty_y1axqb_k$();
      } else {
        tmp = false;
      }
      if (tmp) {
        tmp$ret$0 = false;
        break $l$block_0;
      }
      var inductionVariable_0 = tmp0.first_1;
      var last_0 = tmp0.last_1;
      if (inductionVariable_0 <= last_0)
        do {
          var element = inductionVariable_0;
          inductionVariable_0 = inductionVariable_0 + 1 | 0;
          if (sizes[element] === 0) {
            tmp$ret$0 = true;
            break $l$block_0;
          }
        }
         while (!(element === last_0));
      tmp$ret$0 = false;
    }
    if (tmp$ret$0)
      return new Vote('BREAK');
    var tmp_0 = 0;
    // Inline function 'kotlin.arrayOfNulls' call
    var tmp_1 = Array(len);
    while (tmp_0 < len) {
      var tmp_2 = tmp_0;
      tmp_1[tmp_2] = new Float64Array(sizes[tmp_2]);
      tmp_0 = tmp_0 + 1 | 0;
    }
    var bins = tmp_1;
    var inductionVariable_1 = 0;
    var last_1 = us.length - 1 | 0;
    if (inductionVariable_1 <= last_1)
      do {
        var k_0 = inductionVariable_1;
        inductionVariable_1 = inductionVariable_1 + 1 | 0;
        var j = solve$assess$slot(us, l, len, length, k_0);
        var tmp_3 = bins[j];
        sizes[j] = sizes[j] - 1 | 0;
        tmp_3[sizes[j]] = vs[k_0];
      }
       while (inductionVariable_1 <= last_1);
    var widths = new Float64Array(len);
    var center = new Float64Array(len);
    var inductionVariable_2 = 0;
    var last_2 = bins.length;
    while (inductionVariable_2 < last_2) {
      var j_0 = inductionVariable_2;
      var b = bins[inductionVariable_2];
      inductionVariable_2 = inductionVariable_2 + 1 | 0;
      sort(b);
      // Inline function 'kotlin.collections.getOrElse' call
      var index = numberToInt(0.025 * b.length);
      var tmp_4;
      if (0 <= index ? index <= (b.length - 1 | 0) : false) {
        tmp_4 = b[index];
      } else {
        tmp_4 = 0.0;
      }
      var lo = tmp_4;
      // Inline function 'kotlin.collections.getOrElse' call
      var index_0 = numberToInt(0.975 * b.length);
      var tmp_5;
      if (0 <= index_0 ? index_0 <= (b.length - 1 | 0) : false) {
        tmp_5 = b[index_0];
      } else {
        tmp_5 = 0.0;
      }
      var hi = tmp_5;
      widths[j_0] = hi - lo + 1;
      center[j_0] = (lo + hi) / 2;
    }
    var trunk = mid(InstancePose_instance, copyOfRange(widths, roundToInt(len * 0.325), roundToInt(len * 0.675)));
    if (trunk < 12 || length / trunk < 1.55)
      return new Vote('SECTION');
    // Inline function 'kotlin.collections.mutableMapOf' call
    var bands = LinkedHashMap_init_$Create$();
    var inductionVariable_3 = roundToInt(len * 0.25);
    var last_3 = roundToInt(len * 0.75);
    if (inductionVariable_3 < last_3)
      do {
        var j_1 = inductionVariable_3;
        inductionVariable_3 = inductionVariable_3 + 1 | 0;
        var x = solve$assess$light(l, j_1, length, len, center, widths, x0, c, s, y0, $n, lum, -1);
        var y = solve$assess$light(l, j_1, length, len, center, widths, x0, c, s, y0, $n, lum, 1);
        if (!(x === 0.0) && !(y === 0.0)) {
          // Inline function 'kotlin.collections.set' call
          var value = (x - y) / (x + y + 15);
          bands.put_4fpzoq_k$(j_1, value);
        }
      }
       while (inductionVariable_3 < last_3);
    var shade = mid(InstancePose_instance, toDoubleArray(bands.get_values_ksazhn_k$()));
    var tmp12 = bands.get_values_ksazhn_k$();
    var tmp$ret$10;
    $l$block_1: {
      // Inline function 'kotlin.collections.count' call
      var tmp_6;
      if (isInterface(tmp12, Collection)) {
        tmp_6 = tmp12.isEmpty_y1axqb_k$();
      } else {
        tmp_6 = false;
      }
      if (tmp_6) {
        tmp$ret$10 = 0;
        break $l$block_1;
      }
      var count = 0;
      var _iterator__ex2g4s = tmp12.iterator_jk1svi_k$();
      while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
        var element_0 = _iterator__ex2g4s.next_20eer_k$();
        if (element_0 * shade > 0) {
          count = count + 1 | 0;
          checkCountOverflow(count);
        }
      }
      tmp$ret$10 = count;
    }
    var tmp_7 = tmp$ret$10;
    // Inline function 'kotlin.math.max' call
    var b_0 = bands.get_size_woubt6_k$();
    var consistency = tmp_7 / Math.max(1, b_0);
    // Inline function 'kotlin.math.max' call
    var b_1 = trunk * 0.034;
    var tmp_8 = Math.max(1.6, b_1);
    var tmp_9 = generateSequence(tmp_8, InstancePose$solve$assess$lambda);
    var tmp_10 = takeWhile(tmp_9, InstancePose$solve$assess$lambda_0(trunk));
    var rings = toList_1(map(tmp_10, InstancePose$solve$assess$lambda_1($n)));
    var tmp0_elvis_lhs = solve$assess$end(widths, trunk, r, l, us, $expired, pts, length, lum, $n, rings, vs, center, len, 1);
    var tmp_11;
    if (tmp0_elvis_lhs == null) {
      return new Vote('CANCEL');
    } else {
      tmp_11 = tmp0_elvis_lhs;
    }
    var pos = tmp_11;
    var tmp1_elvis_lhs = solve$assess$end(widths, trunk, r, l, us, $expired, pts, length, lum, $n, rings, vs, center, len, -1);
    var tmp_12;
    if (tmp1_elvis_lhs == null) {
      return new Vote('CANCEL');
    } else {
      tmp_12 = tmp1_elvis_lhs;
    }
    var neg = tmp_12;
    var e = pos.eye_1 - neg.eye_1;
    var t = neg.tail_1 - pos.tail_1;
    var rear = t > 0 ? neg : pos;
    var front = t > 0 ? pos : neg;
    var tmp_13;
    if (rear.waist_1 < 0.76 && rear.expansion_1 > 1.1 && front.expansion_1 < 1.05) {
      // Inline function 'kotlin.math.abs' call
      tmp_13 = Math.abs(t) > 0.22;
    } else {
      tmp_13 = false;
    }
    var strong = tmp_13;
    var tmp_14;
    var tmp_15;
    if (rear.waist_1 < 0.55 && rear.expansion_1 > 1 && front.expansion_1 < 0.9) {
      // Inline function 'kotlin.math.abs' call
      tmp_15 = Math.abs(t) > 0.12;
    } else {
      tmp_15 = false;
    }
    if (tmp_15) {
      tmp_14 = rear.tip_1 > 0.3;
    } else {
      tmp_14 = false;
    }
    var short = tmp_14;
    var tmp_16;
    if (strong || short) {
      // Inline function 'kotlin.math.sign' call
      var tmp$ret$16 = sign(t);
      tmp_16 = numberToInt(tmp$ret$16);
    } else {
      tmp_16 = 0;
    }
    var fan = tmp_16;
    var pupil = e > 0 ? pos : neg;
    var tmp_17;
    var tmp_18;
    var tmp_19;
    var tmp21 = pos.eye_1;
    // Inline function 'kotlin.math.max' call
    var b_2 = neg.eye_1;
    if (Math.max(tmp21, b_2) > 0.67) {
      // Inline function 'kotlin.math.abs' call
      tmp_19 = Math.abs(e) > 0.13;
    } else {
      tmp_19 = false;
    }
    if (tmp_19) {
      tmp_18 = !(pupil.expansion_1 > 1.15 && pupil.waist_1 < 0.67);
    } else {
      tmp_18 = false;
    }
    if (tmp_18) {
      // Inline function 'kotlin.math.sign' call
      var tmp$ret$19 = sign(e);
      tmp_17 = numberToInt(tmp$ret$19);
    } else {
      tmp_17 = 0;
    }
    var eye = tmp_17;
    if (imul(eye, fan) < 0)
      return new Vote('CONFLICT', VOID, VOID, VOID, e, t, VOID, VOID, true);
    var tmp_20;
    if (fan === 0 && !(eye === 0)) {
      var tmp_21;
      if (!(eye > 0 ? neg : pos).tapered_1 || pupil.tapered_1) {
        tmp_21 = true;
      } else {
        var tmp25 = pos.eye_1;
        // Inline function 'kotlin.math.max' call
        var b_3 = neg.eye_1;
        tmp_21 = Math.max(tmp25, b_3) < 0.8;
      }
      tmp_20 = tmp_21;
    } else {
      tmp_20 = false;
    }
    if (tmp_20)
      return new Vote('EYE_ONLY', VOID, VOID, VOID, e, t);
    var h = !(eye === 0) ? eye : fan;
    if (h === 0)
      return new Vote('TIE', VOID, VOID, VOID, e, t);
    var face = h > 0 ? pos : neg;
    var tmp_22;
    var tmp_23;
    if (!(eye === 0)) {
      // Inline function 'kotlin.math.abs' call
      var x_0 = face.offset_1;
      tmp_23 = Math.abs(x_0) > 0.075;
    } else {
      tmp_23 = false;
    }
    if (tmp_23) {
      // Inline function 'kotlin.math.sign' call
      var this_0 = face.offset_1;
      var tmp$ret$22 = sign(this_0);
      tmp_22 = numberToInt(tmp$ret$22);
    } else {
      tmp_22 = 0;
    }
    var iris = tmp_22;
    // Inline function 'kotlin.collections.filterKeys' call
    var result = LinkedHashMap_init_$Create$();
    // Inline function 'kotlin.collections.iterator' call
    var _iterator__ex2g4s_0 = bands.get_entries_p20ztl_k$().iterator_jk1svi_k$();
    while (_iterator__ex2g4s_0.hasNext_bitz1p_k$()) {
      var entry = _iterator__ex2g4s_0.next_20eer_k$();
      var it = entry.get_key_18j28a_k$();
      if ((h > 0 ? (len - 1 | 0) - it | 0 : it) / len < 0.45) {
        result.put_4fpzoq_k$(entry.get_key_18j28a_k$(), entry.get_value_j01efc_k$());
      }
    }
    var shoulder = result.get_values_ksazhn_k$();
    var light = mid(InstancePose_instance, toDoubleArray(shoulder));
    var tmp_24;
    var tmp_25;
    var tmp_26;
    var tmp_27;
    // Inline function 'kotlin.math.sign' call
    var tmp_28 = sign(light);
    // Inline function 'kotlin.math.sign' call
    if (tmp_28 === sign(shade)) {
      tmp_27 = consistency >= 0.62;
    } else {
      tmp_27 = false;
    }
    if (tmp_27) {
      // Inline function 'kotlin.math.abs' call
      tmp_26 = Math.abs(light) > 0.085;
    } else {
      tmp_26 = false;
    }
    if (tmp_26) {
      tmp_25 = shoulder.get_size_woubt6_k$() >= 10;
    } else {
      tmp_25 = false;
    }
    if (tmp_25) {
      var tmp$ret$29;
      $l$block_2: {
        // Inline function 'kotlin.collections.count' call
        var tmp_29;
        if (isInterface(shoulder, Collection)) {
          tmp_29 = shoulder.isEmpty_y1axqb_k$();
        } else {
          tmp_29 = false;
        }
        if (tmp_29) {
          tmp$ret$29 = 0;
          break $l$block_2;
        }
        var count_0 = 0;
        var _iterator__ex2g4s_1 = shoulder.iterator_jk1svi_k$();
        while (_iterator__ex2g4s_1.hasNext_bitz1p_k$()) {
          var element_1 = _iterator__ex2g4s_1.next_20eer_k$();
          if (element_1 * shade > 0) {
            count_0 = count_0 + 1 | 0;
            checkCountOverflow(count_0);
          }
        }
        tmp$ret$29 = count_0;
      }
      tmp_24 = tmp$ret$29 >= 0.8 * shoulder.get_size_woubt6_k$();
    } else {
      tmp_24 = false;
    }
    var supported = tmp_24;
    var tmp_30;
    var tmp_31;
    var tmp_32;
    // Inline function 'kotlin.math.abs' call
    if (Math.abs(shade) > 0.068) {
      tmp_32 = consistency >= 0.73;
    } else {
      tmp_32 = false;
    }
    if (tmp_32) {
      tmp_31 = true;
    } else {
      tmp_31 = supported;
    }
    if (tmp_31) {
      // Inline function 'kotlin.math.sign' call
      var tmp$ret$32 = sign(shade);
      tmp_30 = numberToInt(tmp$ret$32);
    } else {
      tmp_30 = 0;
    }
    var skin = tmp_30;
    var up = imul(iris, skin) < 0 ? 0 : !(iris === 0) ? iris : skin;
    return new Vote(imul(iris, skin) < 0 ? 'BACK_CONFLICT' : 'R1', c * h, s * h, imul(-h | 0, up), e, t, skin, fan);
  }
  function InstancePose$solve$lambda() {
    return false;
  }
  function InstancePose$solve$assess$lambda(it) {
    return it * 1.25;
  }
  function InstancePose$solve$assess$lambda_0($trunk) {
    return function (it) {
      return it <= $trunk * 0.145;
    };
  }
  function invoke$offsets($d, $n, t) {
    var tmp = 0;
    var tmp_0 = new Int32Array(16);
    while (tmp < 16) {
      var tmp_1 = tmp;
      var tmp_2 = t * $d;
      // Inline function 'kotlin.math.sin' call
      var x = tmp_1 * 3.141592653589793 / 8;
      var tmp$ret$0 = Math.sin(x);
      var tmp_3 = imul(roundToInt(tmp_2 * tmp$ret$0), $n);
      var tmp_4 = t * $d;
      // Inline function 'kotlin.math.cos' call
      var x_0 = tmp_1 * 3.141592653589793 / 8;
      var tmp$ret$1 = Math.cos(x_0);
      tmp_0[tmp_1] = tmp_3 + roundToInt(tmp_4 * tmp$ret$1) | 0;
      tmp = tmp + 1 | 0;
    }
    return tmp_0;
  }
  function InstancePose$solve$assess$lambda_1($n) {
    return function (d) {
      // Inline function 'kotlin.arrayOf' call
      // Inline function 'kotlin.js.unsafeCast' call
      // Inline function 'kotlin.js.asDynamic' call
      var tmp$ret$2 = [invoke$offsets(d, $n, 0.56), invoke$offsets(d, $n, 1.35), invoke$offsets(d, $n, 1.95)];
      return to(d, tmp$ret$2);
    };
  }
  function InstancePose() {
  }
  protoOf(InstancePose).solve_oqy52b_k$ = function (p, n, expired) {
    // Inline function 'kotlin.require' call
    // Inline function 'kotlin.require' call
    if (!((1 <= n ? n <= 1024 : false) && p.length === imul(n, n))) {
      var message = 'Failed requirement.';
      throw IllegalArgumentException_init_$Create$_0(toString_1(message));
    }
    var tmp = 0;
    var tmp_0 = p.length;
    var tmp_1 = new Float32Array(tmp_0);
    while (tmp < tmp_0) {
      tmp_1[tmp] = -1.0;
      tmp = tmp + 1 | 0;
    }
    var lum = tmp_1;
    var pts = new Int32Array(p.length);
    var count = 0;
    var x0 = {_v: 0.0};
    var y0 = {_v: 0.0};
    var xx = 0.0;
    var yy = 0.0;
    var xy = 0.0;
    var inductionVariable = 0;
    var last = p.length - 1 | 0;
    if (inductionVariable <= last)
      $l$loop: do {
        var i = inductionVariable;
        inductionVariable = inductionVariable + 1 | 0;
        var rgb = p[i];
        if ((rgb >>> 24 | 0) < 130)
          continue $l$loop;
        var x = i % n | 0;
        var y = i / n | 0;
        var _unary__edvuaz = count;
        count = _unary__edvuaz + 1 | 0;
        pts[_unary__edvuaz] = i;
        x0._v = x0._v + x;
        y0._v = y0._v + y;
        xx = xx + imul(x, x);
        yy = yy + imul(y, y);
        xy = xy + imul(x, y);
        lum[i] = ((rgb >>> 16 | 0) & 255) * 0.3 + ((rgb >>> 8 | 0) & 255) * 0.58 + (rgb & 255) * 0.12;
      }
       while (inductionVariable <= last);
    if (count < 600)
      return new Vote('SPARSE');
    x0._v = x0._v / count;
    y0._v = y0._v / count;
    xx = xx / count - x0._v * x0._v;
    yy = yy / count - y0._v * y0._v;
    xy = xy / count - x0._v * y0._v;
    var tmp1 = xx - yy;
    // Inline function 'kotlin.math.hypot' call
    var y_0 = 2 * xy;
    if (hypot(tmp1, y_0) < 0.34 * (xx + yy))
      return new Vote('UNSTABLE_AXIS');
    var tmp3 = 2 * xy;
    // Inline function 'kotlin.math.atan2' call
    var x_0 = xx - yy;
    var angle = Math.atan2(tmp3, x_0) / 2;
    // Inline function 'kotlin.math.cos' call
    var c = Math.cos(angle);
    // Inline function 'kotlin.math.sin' call
    var s = Math.sin(angle);
    var tmp_2 = 0;
    var tmp_3 = count;
    var tmp_4 = new Float64Array(tmp_3);
    while (tmp_2 < tmp_3) {
      var tmp_5 = tmp_2;
      tmp_4[tmp_5] = ((pts[tmp_5] % n | 0) - x0._v) * c + ((pts[tmp_5] / n | 0) - y0._v) * s;
      tmp_2 = tmp_2 + 1 | 0;
    }
    var us = tmp_4;
    var tmp_6 = 0;
    var tmp_7 = count;
    var tmp_8 = new Float64Array(tmp_7);
    while (tmp_6 < tmp_7) {
      var tmp_9 = tmp_6;
      tmp_8[tmp_9] = -((pts[tmp_9] % n | 0) - x0._v) * s + ((pts[tmp_9] / n | 0) - y0._v) * c;
      tmp_6 = tmp_6 + 1 | 0;
    }
    var vs = tmp_8;
    // Inline function 'kotlin.collections.copyOf' call
    // Inline function 'kotlin.js.asDynamic' call
    // Inline function 'kotlin.apply' call
    var this_0 = us.slice();
    sort(this_0);
    var sorted = this_0;
    var l = sorted[numberToInt(count * 0.003)];
    var r = sorted[numberToInt(count * 0.997)];
    var length = r - l;
    if (length < 74)
      return new Vote('SHORT');
    var first_0 = solve$assess(us, vs, length, c, s, l, x0, y0, n, lum, r, expired, pts, 80);
    if (first_0.reason_1 === 'R1' && first_0.get_known_iu810a_k$() && first_0.side_1 === 0) {
      // Inline function 'kotlin.collections.map' call
      var this_1 = listOf_0([60, 96, 112]);
      // Inline function 'kotlin.collections.mapTo' call
      var destination = ArrayList_init_$Create$_0(collectionSizeOrDefault(this_1, 10));
      var _iterator__ex2g4s = this_1.iterator_jk1svi_k$();
      while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
        var item = _iterator__ex2g4s.next_20eer_k$();
        var tmp$ret$14 = solve$assess(us, vs, length, c, s, l, x0, y0, n, lum, r, expired, pts, item);
        destination.add_utx5q5_k$(tmp$ret$14);
      }
      var votes = destination;
      var tmp$ret$17;
      $l$block_0: {
        // Inline function 'kotlin.collections.any' call
        var tmp_10;
        if (isInterface(votes, Collection)) {
          tmp_10 = votes.isEmpty_y1axqb_k$();
        } else {
          tmp_10 = false;
        }
        if (tmp_10) {
          tmp$ret$17 = false;
          break $l$block_0;
        }
        var _iterator__ex2g4s_0 = votes.iterator_jk1svi_k$();
        while (_iterator__ex2g4s_0.hasNext_bitz1p_k$()) {
          var element = _iterator__ex2g4s_0.next_20eer_k$();
          if (element.conflict_1 || element.reason_1 === 'CANCEL') {
            tmp$ret$17 = true;
            break $l$block_0;
          }
        }
        tmp$ret$17 = false;
      }
      if (tmp$ret$17)
        return first_0;
      // Inline function 'kotlin.collections.filter' call
      // Inline function 'kotlin.collections.filterTo' call
      var destination_0 = ArrayList_init_$Create$();
      var _iterator__ex2g4s_1 = votes.iterator_jk1svi_k$();
      while (_iterator__ex2g4s_1.hasNext_bitz1p_k$()) {
        var element_0 = _iterator__ex2g4s_1.next_20eer_k$();
        if (element_0.get_known_iu810a_k$() && element_0.hx_1 * first_0.hx_1 + element_0.hy_1 * first_0.hy_1 > 0.9) {
          destination_0.add_utx5q5_k$(element_0);
        }
      }
      var sameHead = destination_0;
      // Inline function 'kotlin.collections.filter' call
      // Inline function 'kotlin.collections.filterTo' call
      var destination_1 = ArrayList_init_$Create$();
      var _iterator__ex2g4s_2 = sameHead.iterator_jk1svi_k$();
      while (_iterator__ex2g4s_2.hasNext_bitz1p_k$()) {
        var element_1 = _iterator__ex2g4s_2.next_20eer_k$();
        if (!(element_1.side_1 === 0) && !(element_1.skin_1 === 0)) {
          destination_1.add_utx5q5_k$(element_1);
        }
      }
      var full = destination_1;
      var tmp_11;
      var tmp_12;
      var tmp_13;
      if (sameHead.get_size_woubt6_k$() >= 2 && full.get_size_woubt6_k$() >= 2) {
        var tmp$ret$25;
        $l$block_2: {
          // Inline function 'kotlin.collections.all' call
          var tmp_14;
          if (isInterface(full, Collection)) {
            tmp_14 = full.isEmpty_y1axqb_k$();
          } else {
            tmp_14 = false;
          }
          if (tmp_14) {
            tmp$ret$25 = true;
            break $l$block_2;
          }
          var _iterator__ex2g4s_3 = full.iterator_jk1svi_k$();
          while (_iterator__ex2g4s_3.hasNext_bitz1p_k$()) {
            var element_2 = _iterator__ex2g4s_3.next_20eer_k$();
            if (!(element_2.side_1 === first(full).side_1)) {
              tmp$ret$25 = false;
              break $l$block_2;
            }
          }
          tmp$ret$25 = true;
        }
        tmp_13 = tmp$ret$25;
      } else {
        tmp_13 = false;
      }
      if (tmp_13) {
        var tmp$ret$27;
        $l$block_4: {
          // Inline function 'kotlin.collections.all' call
          var tmp_15;
          if (isInterface(sameHead, Collection)) {
            tmp_15 = sameHead.isEmpty_y1axqb_k$();
          } else {
            tmp_15 = false;
          }
          if (tmp_15) {
            tmp$ret$27 = true;
            break $l$block_4;
          }
          var _iterator__ex2g4s_4 = sameHead.iterator_jk1svi_k$();
          while (_iterator__ex2g4s_4.hasNext_bitz1p_k$()) {
            var element_3 = _iterator__ex2g4s_4.next_20eer_k$();
            if (!(element_3.side_1 === 0 || element_3.side_1 === first(full).side_1)) {
              tmp$ret$27 = false;
              break $l$block_4;
            }
          }
          tmp$ret$27 = true;
        }
        tmp_12 = tmp$ret$27;
      } else {
        tmp_12 = false;
      }
      if (tmp_12) {
        tmp_11 = first(full).copy$default_iapa8c_k$('REBIN_DORSAL');
      } else {
        tmp_11 = first_0;
      }
      return tmp_11;
    }
    if (!(first_0.reason_1 === 'TIE') && !(first_0.reason_1 === 'EYE_ONLY'))
      return first_0;
    // Inline function 'kotlin.collections.map' call
    var this_2 = listOf_0([60, 96, 112]);
    // Inline function 'kotlin.collections.mapTo' call
    var destination_2 = ArrayList_init_$Create$_0(collectionSizeOrDefault(this_2, 10));
    var _iterator__ex2g4s_5 = this_2.iterator_jk1svi_k$();
    while (_iterator__ex2g4s_5.hasNext_bitz1p_k$()) {
      var item_0 = _iterator__ex2g4s_5.next_20eer_k$();
      var tmp$ret$29 = solve$assess(us, vs, length, c, s, l, x0, y0, n, lum, r, expired, pts, item_0);
      destination_2.add_utx5q5_k$(tmp$ret$29);
    }
    var votes_0 = destination_2;
    var tmp$ret$32;
    $l$block_6: {
      // Inline function 'kotlin.collections.any' call
      var tmp_16;
      if (isInterface(votes_0, Collection)) {
        tmp_16 = votes_0.isEmpty_y1axqb_k$();
      } else {
        tmp_16 = false;
      }
      if (tmp_16) {
        tmp$ret$32 = false;
        break $l$block_6;
      }
      var _iterator__ex2g4s_6 = votes_0.iterator_jk1svi_k$();
      while (_iterator__ex2g4s_6.hasNext_bitz1p_k$()) {
        var element_4 = _iterator__ex2g4s_6.next_20eer_k$();
        if (element_4.conflict_1 || element_4.reason_1 === 'CANCEL') {
          tmp$ret$32 = true;
          break $l$block_6;
        }
      }
      tmp$ret$32 = false;
    }
    if (tmp$ret$32)
      return first_0;
    // Inline function 'kotlin.collections.filter' call
    // Inline function 'kotlin.collections.filterTo' call
    var destination_3 = ArrayList_init_$Create$();
    var _iterator__ex2g4s_7 = votes_0.iterator_jk1svi_k$();
    while (_iterator__ex2g4s_7.hasNext_bitz1p_k$()) {
      var element_5 = _iterator__ex2g4s_7.next_20eer_k$();
      if (!(element_5.fan_1 === 0)) {
        destination_3.add_utx5q5_k$(element_5);
      }
    }
    var heads = destination_3;
    var tmp_17;
    if (heads.get_size_woubt6_k$() < 2) {
      tmp_17 = true;
    } else {
      var tmp$ret$37;
      $l$block_8: {
        // Inline function 'kotlin.collections.any' call
        var tmp_18;
        if (isInterface(heads, Collection)) {
          tmp_18 = heads.isEmpty_y1axqb_k$();
        } else {
          tmp_18 = false;
        }
        if (tmp_18) {
          tmp$ret$37 = false;
          break $l$block_8;
        }
        var _iterator__ex2g4s_8 = heads.iterator_jk1svi_k$();
        while (_iterator__ex2g4s_8.hasNext_bitz1p_k$()) {
          var element_6 = _iterator__ex2g4s_8.next_20eer_k$();
          if (!(element_6.fan_1 === first(heads).fan_1)) {
            tmp$ret$37 = true;
            break $l$block_8;
          }
        }
        tmp$ret$37 = false;
      }
      tmp_17 = tmp$ret$37;
    }
    if (tmp_17)
      return first_0;
    // Inline function 'kotlin.collections.filter' call
    // Inline function 'kotlin.collections.filterTo' call
    var destination_4 = ArrayList_init_$Create$();
    var _iterator__ex2g4s_9 = heads.iterator_jk1svi_k$();
    while (_iterator__ex2g4s_9.hasNext_bitz1p_k$()) {
      var element_7 = _iterator__ex2g4s_9.next_20eer_k$();
      if (!(element_7.side_1 === 0) && !(element_7.skin_1 === 0)) {
        destination_4.add_utx5q5_k$(element_7);
      }
    }
    var full_0 = destination_4;
    var tmp_19;
    var tmp_20;
    if (full_0.get_size_woubt6_k$() >= 2) {
      var tmp$ret$42;
      $l$block_10: {
        // Inline function 'kotlin.collections.all' call
        var tmp_21;
        if (isInterface(heads, Collection)) {
          tmp_21 = heads.isEmpty_y1axqb_k$();
        } else {
          tmp_21 = false;
        }
        if (tmp_21) {
          tmp$ret$42 = true;
          break $l$block_10;
        }
        var _iterator__ex2g4s_10 = heads.iterator_jk1svi_k$();
        while (_iterator__ex2g4s_10.hasNext_bitz1p_k$()) {
          var element_8 = _iterator__ex2g4s_10.next_20eer_k$();
          if (!(element_8.side_1 === 0 || element_8.side_1 === first(full_0).side_1)) {
            tmp$ret$42 = false;
            break $l$block_10;
          }
        }
        tmp$ret$42 = true;
      }
      tmp_20 = tmp$ret$42;
    } else {
      tmp_20 = false;
    }
    if (tmp_20) {
      tmp_19 = first(full_0).copy$default_iapa8c_k$('REBIN');
    } else {
      tmp_19 = first(heads).copy$default_iapa8c_k$('REBIN_HEAD', VOID, VOID, 0);
    }
    return tmp_19;
  };
  protoOf(InstancePose).solve$default_x9audz_k$ = function (p, n, expired, $super) {
    var tmp;
    if (expired === VOID) {
      tmp = InstancePose$solve$lambda;
    } else {
      tmp = expired;
    }
    expired = tmp;
    return $super === VOID ? this.solve_oqy52b_k$(p, n, expired) : $super.solve_oqy52b_k$.call(this, p, n, expired);
  };
  var InstancePose_instance;
  function InstancePose_getInstance() {
    return InstancePose_instance;
  }
  function Config(eye, tail, minHead, minBack) {
    eye = eye === VOID ? 1.0 : eye;
    tail = tail === VOID ? 1.0 : tail;
    minHead = minHead === VOID ? 0.28 : minHead;
    minBack = minBack === VOID ? 0.21 : minBack;
    this.eye_1 = eye;
    this.tail_1 = tail;
    this.minHead_1 = minHead;
    this.minBack_1 = minBack;
  }
  protoOf(Config).toString = function () {
    return 'Config(eye=' + this.eye_1 + ', tail=' + this.tail_1 + ', minHead=' + this.minHead_1 + ', minBack=' + this.minBack_1 + ')';
  };
  protoOf(Config).hashCode = function () {
    var result = getNumberHashCode(this.eye_1);
    result = imul(result, 31) + getNumberHashCode(this.tail_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.minHead_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.minBack_1) | 0;
    return result;
  };
  protoOf(Config).equals = function (other) {
    if (this === other)
      return true;
    if (!(other instanceof Config))
      return false;
    var tmp0_other_with_cast = other instanceof Config ? other : THROW_CCE();
    if (!equals(this.eye_1, tmp0_other_with_cast.eye_1))
      return false;
    if (!equals(this.tail_1, tmp0_other_with_cast.tail_1))
      return false;
    if (!equals(this.minHead_1, tmp0_other_with_cast.minHead_1))
      return false;
    if (!equals(this.minBack_1, tmp0_other_with_cast.minBack_1))
      return false;
    return true;
  };
  function Verdict(route, head, dorsal, turn, headScore, dorsalScore, eye, tail, shoulder, eyeSide, shade, reason) {
    head = head === VOID ? 0 : head;
    dorsal = dorsal === VOID ? 0 : dorsal;
    turn = turn === VOID ? null : turn;
    headScore = headScore === VOID ? 0.0 : headScore;
    dorsalScore = dorsalScore === VOID ? 0.0 : dorsalScore;
    eye = eye === VOID ? 0.0 : eye;
    tail = tail === VOID ? 0.0 : tail;
    shoulder = shoulder === VOID ? 0.0 : shoulder;
    eyeSide = eyeSide === VOID ? 0.0 : eyeSide;
    shade = shade === VOID ? 0.0 : shade;
    reason = reason === VOID ? route : reason;
    this.route_1 = route;
    this.head_1 = head;
    this.dorsal_1 = dorsal;
    this.turn_1 = turn;
    this.headScore_1 = headScore;
    this.dorsalScore_1 = dorsalScore;
    this.eye_1 = eye;
    this.tail_1 = tail;
    this.shoulder_1 = shoulder;
    this.eyeSide_1 = eyeSide;
    this.shade_1 = shade;
    this.reason_1 = reason;
  }
  protoOf(Verdict).toString = function () {
    return 'Verdict(route=' + this.route_1 + ', head=' + this.head_1 + ', dorsal=' + this.dorsal_1 + ', turn=' + this.turn_1 + ', headScore=' + this.headScore_1 + ', dorsalScore=' + this.dorsalScore_1 + ', eye=' + this.eye_1 + ', tail=' + this.tail_1 + ', shoulder=' + this.shoulder_1 + ', eyeSide=' + this.eyeSide_1 + ', shade=' + this.shade_1 + ', reason=' + this.reason_1 + ')';
  };
  protoOf(Verdict).hashCode = function () {
    var result = getStringHashCode(this.route_1);
    result = imul(result, 31) + this.head_1 | 0;
    result = imul(result, 31) + this.dorsal_1 | 0;
    result = imul(result, 31) + (this.turn_1 == null ? 0 : getNumberHashCode(this.turn_1)) | 0;
    result = imul(result, 31) + getNumberHashCode(this.headScore_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.dorsalScore_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.eye_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.tail_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.shoulder_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.eyeSide_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.shade_1) | 0;
    result = imul(result, 31) + getStringHashCode(this.reason_1) | 0;
    return result;
  };
  protoOf(Verdict).equals = function (other) {
    if (this === other)
      return true;
    if (!(other instanceof Verdict))
      return false;
    var tmp0_other_with_cast = other instanceof Verdict ? other : THROW_CCE();
    if (!(this.route_1 === tmp0_other_with_cast.route_1))
      return false;
    if (!(this.head_1 === tmp0_other_with_cast.head_1))
      return false;
    if (!(this.dorsal_1 === tmp0_other_with_cast.dorsal_1))
      return false;
    if (!equals(this.turn_1, tmp0_other_with_cast.turn_1))
      return false;
    if (!equals(this.headScore_1, tmp0_other_with_cast.headScore_1))
      return false;
    if (!equals(this.dorsalScore_1, tmp0_other_with_cast.dorsalScore_1))
      return false;
    if (!equals(this.eye_1, tmp0_other_with_cast.eye_1))
      return false;
    if (!equals(this.tail_1, tmp0_other_with_cast.tail_1))
      return false;
    if (!equals(this.shoulder_1, tmp0_other_with_cast.shoulder_1))
      return false;
    if (!equals(this.eyeSide_1, tmp0_other_with_cast.eyeSide_1))
      return false;
    if (!equals(this.shade_1, tmp0_other_with_cast.shade_1))
      return false;
    if (!(this.reason_1 === tmp0_other_with_cast.reason_1))
      return false;
    return true;
  };
  function unit($this, _this__u8e3s4) {
    return coerceIn_0(_this__u8e3s4, 0.0, 1.0);
  }
  function sat($this, _this__u8e3s4) {
    return coerceIn_0(_this__u8e3s4, -1.0, 1.0);
  }
  function median($this, x) {
    // Inline function 'kotlin.collections.isEmpty' call
    if (x.length === 0)
      return 0.0;
    sort(x);
    return 0.5 * (x[x.length / 2 | 0] + x[(x.length - 1 | 0) / 2 | 0]);
  }
  function measure$reject(out, i) {
    out[0] = i;
    return out;
  }
  function measure$index(u, a, len, i) {
    return coerceIn(numberToInt((u[i] - a) / len * 72), 0, 71);
  }
  function measure$band(w, trunk, j, k) {
    return median(PoseR2_instance, copyOfRange(w, j, j + k | 0)) / trunk;
  }
  function measure$band$default(w, trunk, j, k, $super) {
    k = k === VOID ? 4 : k;
    return measure$band(w, trunk, j, k);
  }
  function PoseR2() {
    this.VERSION_1 = 'r2.0-lab.1';
    this.BINS_1 = 72;
    this.N_1 = 384;
  }
  protoOf(PoseR2).raster_csaf4a_k$ = function (argb, w, h, n) {
    var tmp;
    var tmp_0;
    if (w > 0 && h > 0) {
      // Inline function 'kotlin.Long.times' call
      tmp_0 = toLong(w).times_99rz9a_k$(toLong(h)).equals(toLong(argb.length));
    } else {
      tmp_0 = false;
    }
    if (tmp_0) {
      tmp = 96 <= n ? n <= 512 : false;
    } else {
      tmp = false;
    }
    // Inline function 'kotlin.require' call
    // Inline function 'kotlin.require' call
    if (!tmp) {
      var message = 'Failed requirement.';
      throw IllegalArgumentException_init_$Create$_0(toString_1(message));
    }
    var tmp_1 = n - 8 | 0;
    // Inline function 'kotlin.math.max' call
    var scale = tmp_1 / Math.max(w, h);
    var dst = new Int32Array(imul(n, n));
    var inductionVariable = 0;
    if (inductionVariable < n)
      $l$loop: do {
        var y = inductionVariable;
        inductionVariable = inductionVariable + 1 | 0;
        // Inline function 'kotlin.math.floor' call
        var x = (y + 0.5 - n * 0.5) / scale + h * 0.5;
        var tmp$ret$5 = Math.floor(x);
        var v = numberToInt(tmp$ret$5);
        if (!(0 <= v ? v < h : false))
          continue $l$loop;
        var inductionVariable_0 = 0;
        if (inductionVariable_0 < n)
          do {
            var x_0 = inductionVariable_0;
            inductionVariable_0 = inductionVariable_0 + 1 | 0;
            // Inline function 'kotlin.math.floor' call
            var x_1 = (x_0 + 0.5 - n * 0.5) / scale + w * 0.5;
            var tmp$ret$6 = Math.floor(x_1);
            var u = numberToInt(tmp$ret$6);
            if (0 <= u ? u < w : false) {
              dst[imul(y, n) + x_0 | 0] = argb[imul(v, w) + u | 0];
            }
          }
           while (inductionVariable_0 < n);
      }
       while (inductionVariable < n);
    return dst;
  };
  protoOf(PoseR2).raster$default_x4fii1_k$ = function (argb, w, h, n, $super) {
    n = n === VOID ? 384 : n;
    return $super === VOID ? this.raster_csaf4a_k$(argb, w, h, n) : $super.raster_csaf4a_k$.call(this, argb, w, h, n);
  };
  protoOf(PoseR2).measure_vtyjt9_k$ = function (p, n, edge) {
    // Inline function 'kotlin.require' call
    // Inline function 'kotlin.require' call
    if (!((96 <= n ? n <= 512 : false) && p.length === imul(n, n))) {
      var message = 'Failed requirement.';
      throw IllegalArgumentException_init_$Create$_0(toString_1(message));
    }
    var out = new Float64Array(108);
    out[31] = n;
    out[32] = edge;
    var sx = {_v: 0.0};
    var sy = {_v: 0.0};
    var sxx = 0.0;
    var syy = 0.0;
    var sxy = 0.0;
    var tmp = 0;
    var tmp_0 = imul(n, n);
    var tmp_1 = new Float64Array(tmp_0);
    while (tmp < tmp_0) {
      tmp_1[tmp] = -1.0;
      tmp = tmp + 1 | 0;
    }
    var lum = tmp_1;
    var ix = new Int32Array(imul(n, n));
    var count = 0;
    var inductionVariable = 0;
    var last = p.length - 1 | 0;
    if (inductionVariable <= last)
      $l$loop: do {
        var i = inductionVariable;
        inductionVariable = inductionVariable + 1 | 0;
        var z = p[i];
        if ((z >>> 24 | 0) < 130)
          continue $l$loop;
        var x = i % n | 0;
        var y = i / n | 0;
        sx._v = sx._v + x;
        sy._v = sy._v + y;
        sxx = sxx + imul(x, x);
        syy = syy + imul(y, y);
        sxy = sxy + imul(x, y);
        var _unary__edvuaz = count;
        count = _unary__edvuaz + 1 | 0;
        ix[_unary__edvuaz] = i;
        lum[i] = 0.299 * ((z >>> 16 | 0) & 255) + 0.587 * ((z >>> 8 | 0) & 255) + 0.114 * (z & 255);
      }
       while (inductionVariable <= last);
    out[30] = count;
    if (count < 600)
      return measure$reject(out, 1);
    sx._v = sx._v / count;
    sy._v = sy._v / count;
    sxx = sxx / count - sx._v * sx._v;
    syy = syy / count - sy._v * sy._v;
    sxy = sxy / count - sx._v * sy._v;
    var tmp1 = 2 * sxy;
    // Inline function 'kotlin.math.atan2' call
    var x_0 = sxx - syy;
    var angle = 0.5 * Math.atan2(tmp1, x_0);
    // Inline function 'kotlin.math.cos' call
    var c = Math.cos(angle);
    // Inline function 'kotlin.math.sin' call
    var s = Math.sin(angle);
    out[1] = sx._v;
    out[2] = sy._v;
    out[3] = c;
    out[4] = s;
    var tmp5 = sxx - syy;
    // Inline function 'kotlin.math.hypot' call
    var y_0 = 2 * sxy;
    var tmp_2 = hypot(tmp5, y_0);
    // Inline function 'kotlin.math.max' call
    var b = sxx + syy;
    out[8] = tmp_2 / Math.max(1.0, b);
    if (out[8] < 0.34)
      return measure$reject(out, 2);
    var tmp_3 = 0;
    var tmp_4 = count;
    var tmp_5 = new Float64Array(tmp_4);
    while (tmp_3 < tmp_4) {
      var tmp_6 = tmp_3;
      tmp_5[tmp_6] = ((ix[tmp_6] % n | 0) - sx._v) * c + ((ix[tmp_6] / n | 0) - sy._v) * s;
      tmp_3 = tmp_3 + 1 | 0;
    }
    var u = tmp_5;
    var tmp_7 = 0;
    var tmp_8 = count;
    var tmp_9 = new Float64Array(tmp_8);
    while (tmp_7 < tmp_8) {
      var tmp_10 = tmp_7;
      tmp_9[tmp_10] = -((ix[tmp_10] % n | 0) - sx._v) * s + ((ix[tmp_10] / n | 0) - sy._v) * c;
      tmp_7 = tmp_7 + 1 | 0;
    }
    var v = tmp_9;
    // Inline function 'kotlin.collections.copyOf' call
    // Inline function 'kotlin.js.asDynamic' call
    var z_0 = u.slice();
    sort(z_0);
    var a = z_0[numberToInt(0.003 * count)];
    var b_0 = z_0[(count - 1 | 0) - numberToInt(0.003 * count) | 0];
    var len = b_0 - a;
    out[5] = a;
    out[6] = b_0;
    if (len < 72)
      return measure$reject(out, 3);
    var size = new Int32Array(72);
    var inductionVariable_0 = 0;
    var last_0 = u.length - 1 | 0;
    if (inductionVariable_0 <= last_0)
      do {
        var i_0 = inductionVariable_0;
        inductionVariable_0 = inductionVariable_0 + 1 | 0;
        var _index_0__fvwizt = measure$index(u, a, len, i_0);
        size[_index_0__fvwizt] = size[_index_0__fvwizt] + 1 | 0;
      }
       while (inductionVariable_0 <= last_0);
    var tmp10 = until(2, 70);
    var tmp$ret$13;
    $l$block_0: {
      // Inline function 'kotlin.collections.any' call
      var tmp_11;
      if (isInterface(tmp10, Collection)) {
        tmp_11 = tmp10.isEmpty_y1axqb_k$();
      } else {
        tmp_11 = false;
      }
      if (tmp_11) {
        tmp$ret$13 = false;
        break $l$block_0;
      }
      var inductionVariable_1 = tmp10.first_1;
      var last_1 = tmp10.last_1;
      if (inductionVariable_1 <= last_1)
        do {
          var element = inductionVariable_1;
          inductionVariable_1 = inductionVariable_1 + 1 | 0;
          if (size[element] < 2) {
            tmp$ret$13 = true;
            break $l$block_0;
          }
        }
         while (!(element === last_1));
      tmp$ret$13 = false;
    }
    if (tmp$ret$13)
      return measure$reject(out, 4);
    var tmp_12 = 0;
    // Inline function 'kotlin.arrayOfNulls' call
    var tmp_13 = Array(72);
    while (tmp_12 < 72) {
      var tmp_14 = tmp_12;
      tmp_13[tmp_14] = new Float64Array(size[tmp_14]);
      tmp_12 = tmp_12 + 1 | 0;
    }
    var rows = tmp_13;
    var inductionVariable_2 = 0;
    var last_2 = u.length - 1 | 0;
    if (inductionVariable_2 <= last_2)
      do {
        var i_1 = inductionVariable_2;
        inductionVariable_2 = inductionVariable_2 + 1 | 0;
        var j = measure$index(u, a, len, i_1);
        var tmp_15 = rows[j];
        size[j] = size[j] - 1 | 0;
        tmp_15[size[j]] = v[i_1];
      }
       while (inductionVariable_2 <= last_2);
    var width = new Float64Array(72);
    var center = new Float64Array(72);
    var inductionVariable_3 = 0;
    var last_3 = rows.length;
    $l$loop_0: while (inductionVariable_3 < last_3) {
      var i_2 = inductionVariable_3;
      var row = rows[inductionVariable_3];
      inductionVariable_3 = inductionVariable_3 + 1 | 0;
      // Inline function 'kotlin.collections.isEmpty' call
      if (row.length === 0)
        continue $l$loop_0;
      sort(row);
      var q = numberToInt(0.035 * row.length);
      var l = row[q];
      var r = row[get_lastIndex(row) - q | 0];
      width[i_2] = r - l + 1;
      center[i_2] = (l + r) / 2;
      out[36 + i_2 | 0] = width[i_2];
    }
    var trunk = median(this, copyOfRange(width, 24, 48));
    out[7] = trunk;
    if (trunk < 9 || len / trunk < 1.5)
      return measure$reject(out, 5);
    out[28] = median(this, copyOfRange(center, 1, 6));
    out[29] = median(this, copyOfRange(center, 66, 71));
    var curve = median(this, copyOfRange(center, 29, 43)) - (out[28] + out[29]) * 0.5;
    // Inline function 'kotlin.math.abs' call
    out[9] = Math.abs(curve) / len;
    var tmp_16 = 0;
    // Inline function 'kotlin.arrayOfNulls' call
    var tmp_17 = Array(144);
    while (tmp_16 < 144) {
      var tmp_18 = tmp_16;
      tmp_17[tmp_18] = new Float64Array(rows[tmp_18 / 2 | 0].length);
      tmp_16 = tmp_16 + 1 | 0;
    }
    var vals = tmp_17;
    var used = new Int32Array(144);
    var inductionVariable_4 = 0;
    var last_4 = u.length - 1 | 0;
    if (inductionVariable_4 <= last_4)
      $l$loop_1: do {
        var i_3 = inductionVariable_4;
        inductionVariable_4 = inductionVariable_4 + 1 | 0;
        var j_0 = measure$index(u, a, len, i_3);
        var tmp_19 = v[i_3] - center[j_0];
        // Inline function 'kotlin.math.max' call
        var b_1 = width[j_0];
        var dy = tmp_19 / Math.max(1.0, b_1);
        // Inline function 'kotlin.math.abs' call
        var containsArg = Math.abs(dy);
        if (!(0.14 <= containsArg ? containsArg <= 0.395 : false))
          continue $l$loop_1;
        var k = imul(2, j_0) + (dy > 0 ? 1 : 0) | 0;
        var tmp_20 = vals[k];
        var _unary__edvuaz_0 = used[k];
        used[k] = _unary__edvuaz_0 + 1 | 0;
        tmp_20[_unary__edvuaz_0] = lum[ix[i_3]];
      }
       while (inductionVariable_4 <= last_4);
    var contrast = new Float64Array(72);
    var inductionVariable_5 = 0;
    if (inductionVariable_5 < 72)
      $l$loop_2: do {
        var j_1 = inductionVariable_5;
        inductionVariable_5 = inductionVariable_5 + 1 | 0;
        var k_0 = imul(j_1, 2);
        if (used[k_0] < 6 || used[k_0 + 1 | 0] < 6)
          continue $l$loop_2;
        var lo = median(this, copyOf(vals[k_0], used[k_0]));
        var hi = median(this, copyOf(vals[k_0 + 1 | 0], used[k_0 + 1 | 0]));
        contrast[j_1] = (lo - hi) / (lo + hi + 24.0);
      }
       while (inductionVariable_5 < 72);
    out[10] = median(this, copyOfRange(contrast, 14, 58));
    var tmp19 = until(14, 58);
    var tmp$ret$23;
    $l$block_1: {
      // Inline function 'kotlin.collections.count' call
      var tmp_21;
      if (isInterface(tmp19, Collection)) {
        tmp_21 = tmp19.isEmpty_y1axqb_k$();
      } else {
        tmp_21 = false;
      }
      if (tmp_21) {
        tmp$ret$23 = 0;
        break $l$block_1;
      }
      var count_0 = 0;
      var inductionVariable_6 = tmp19.first_1;
      var last_5 = tmp19.last_1;
      if (inductionVariable_6 <= last_5)
        do {
          var element_0 = inductionVariable_6;
          inductionVariable_6 = inductionVariable_6 + 1 | 0;
          if (contrast[element_0] * out[10] > 0) {
            count_0 = count_0 + 1 | 0;
            checkCountOverflow(count_0);
          }
        }
         while (!(element_0 === last_5));
      tmp$ret$23 = count_0;
    }
    out[11] = tmp$ret$23 / 44.0;
    out[33] = median(this, copyOfRange(contrast, 12, 32));
    out[34] = median(this, copyOfRange(contrast, 40, 60));
    out[35] = count / (len * trunk);
    var dirs = 16;
    // Inline function 'kotlin.collections.mutableListOf' call
    var rings = ArrayList_init_$Create$();
    // Inline function 'kotlin.collections.mutableListOf' call
    var radii = ArrayList_init_$Create$();
    // Inline function 'kotlin.math.max' call
    var b_2 = 0.028 * trunk;
    var radius = Math.max(1.6, b_2);
    $l$loop_3: while (true) {
      var tmp_22 = radius;
      var tmp23 = 0.145 * trunk;
      // Inline function 'kotlin.math.min' call
      var b_3 = 0.047 * len;
      if (!(tmp_22 <= Math.min(tmp23, b_3))) {
        break $l$loop_3;
      }
      var r_0 = radius;
      radii.add_utx5q5_k$(r_0);
      var tmp_23 = 0;
      var tmp_24 = imul(dirs, 3);
      var tmp_25 = new Int32Array(tmp_24);
      while (tmp_23 < tmp_24) {
        var tmp_26 = tmp_23;
        var phi = imul(tmp_26 % dirs | 0, 2) * 3.141592653589793 / dirs;
        var tmp0_subject = tmp_26 / dirs | 0;
        var t = r_0 * (tmp0_subject === 0 ? 0.61 : tmp0_subject === 1 ? 1.44 : 2.05);
        // Inline function 'kotlin.math.sin' call
        var tmp$ret$29 = Math.sin(phi);
        var tmp_27 = imul(roundToInt(t * tmp$ret$29), n);
        // Inline function 'kotlin.math.cos' call
        var tmp$ret$30 = Math.cos(phi);
        tmp_25[tmp_26] = tmp_27 + roundToInt(t * tmp$ret$30) | 0;
        tmp_23 = tmp_23 + 1 | 0;
      }
      rings.add_utx5q5_k$(tmp_25);
      radius = radius * 1.25;
    }
    var inductionVariable_7 = 0;
    if (inductionVariable_7 <= 1)
      do {
        var side = inductionVariable_7;
        inductionVariable_7 = inductionVariable_7 + 1 | 0;
        var w = side === 0 ? width : reversedArray(width);
        var tmp27 = numberRangeToNumber(6, 19);
        var tmp$ret$32;
        $l$block_3: {
          // Inline function 'kotlin.collections.minByOrNull' call
          var iterator = tmp27.iterator_jk1svi_k$();
          if (!iterator.hasNext_bitz1p_k$()) {
            tmp$ret$32 = null;
            break $l$block_3;
          }
          var minElem = iterator.next_20eer_k$();
          if (!iterator.hasNext_bitz1p_k$()) {
            tmp$ret$32 = minElem;
            break $l$block_3;
          }
          var it = minElem;
          var minValue = measure$band$default(w, trunk, it);
          do {
            var e = iterator.next_20eer_k$();
            var v_0 = measure$band$default(w, trunk, e);
            if (compareTo(minValue, v_0) > 0) {
              minElem = e;
              minValue = v_0;
            }
          }
           while (iterator.hasNext_bitz1p_k$());
          tmp$ret$32 = minElem;
        }
        var neck = ensureNotNull(tmp$ret$32);
        var waist = measure$band$default(w, trunk, neck);
        // Inline function 'kotlin.math.max' call
        var b_4 = neck - 4 | 0;
        var tmp$ret$35 = Math.max(1, b_4);
        // Inline function 'kotlin.collections.maxOf' call
        var iterator_0 = numberRangeToNumber(1, tmp$ret$35).iterator_jk1svi_k$();
        if (!iterator_0.hasNext_bitz1p_k$())
          throw NoSuchElementException_init_$Create$();
        var it_0 = iterator_0.next_20eer_k$();
        var maxValue = measure$band(w, trunk, it_0, 3);
        while (iterator_0.hasNext_bitz1p_k$()) {
          var it_1 = iterator_0.next_20eer_k$();
          var v_1 = measure$band(w, trunk, it_1, 3);
          // Inline function 'kotlin.comparisons.maxOf' call
          var a_0 = maxValue;
          maxValue = Math.max(a_0, v_1);
        }
        var tip = maxValue;
        // Inline function 'kotlin.math.max' call
        var expansion = tip / Math.max(0.05, waist);
        var fan = unit(this, (expansion - 1.01) / 0.35) * unit(this, (0.88 - waist) / 0.33) * (0.55 + 0.45 * unit(this, (measure$band(w, trunk, 20, 8) - waist) / 0.32));
        out[20 + side | 0] = fan;
        out[22 + side | 0] = waist;
        out[24 + side | 0] = tip;
        out[26 + side | 0] = measure$band(w, trunk, 9, 11);
        var key = 14 + imul(3, side) | 0;
        var inductionVariable_8 = 0;
        var last_6 = u.length - 1 | 0;
        if (inductionVariable_8 <= last_6)
          $l$loop_6: do {
            var i_4 = inductionVariable_8;
            inductionVariable_8 = inductionVariable_8 + 1 | 0;
            var dist = (side === 0 ? u[i_4] - a : b_0 - u[i_4]) / len;
            if (!(0.028 <= dist ? dist <= 0.265 : false))
              continue $l$loop_6;
            var j_2 = ix[i_4];
            var q_0 = lum[j_2];
            if (q_0 > 122.0)
              continue $l$loop_6;
            var x_1 = j_2 % n | 0;
            var y_1 = j_2 / n | 0;
            var tmp_28 = v[i_4] - center[measure$index(u, a, len, i_4)];
            // Inline function 'kotlin.math.max' call
            var b_5 = width[measure$index(u, a, len, i_4)];
            var off = tmp_28 / Math.max(1.0, b_5);
            // Inline function 'kotlin.math.abs' call
            if (Math.abs(off) > 0.437)
              continue $l$loop_6;
            var iterator_1 = rings.iterator_jk1svi_k$();
            var index = 0;
            $l$loop_9: while (iterator_1.hasNext_bitz1p_k$()) {
              var ri = index;
              index = index + 1 | 0;
              var ring = iterator_1.next_20eer_k$();
              // Inline function 'kotlin.math.min' call
              var tmp44 = Math.min(x_1, y_1);
              var tmp42 = (n - 1 | 0) - x_1 | 0;
              // Inline function 'kotlin.math.min' call
              var b_6 = (n - 1 | 0) - y_1 | 0;
              // Inline function 'kotlin.math.min' call
              var b_7 = Math.min(tmp42, b_6);
              if (Math.min(tmp44, b_7) < radii.get_c1px32_k$(ri) * 2.1)
                continue $l$loop_9;
              var good = 0;
              var near = 0;
              var covered = 0;
              var both = 0;
              var total = 0.0;
              var symmetry = 0;
              var bits = 0;
              var inductionVariable_9 = 0;
              if (inductionVariable_9 < dirs)
                $l$loop_8: do {
                  var k_1 = inductionVariable_9;
                  inductionVariable_9 = inductionVariable_9 + 1 | 0;
                  var inner = lum[j_2 + ring[k_1] | 0];
                  var edge1 = lum[j_2 + ring[k_1 + dirs | 0] | 0];
                  var edge2 = lum[j_2 + ring[k_1 + imul(dirs, 2) | 0] | 0];
                  // Inline function 'kotlin.math.max' call
                  var outer = Math.max(edge1, edge2);
                  if (inner < 0 || outer < 0)
                    continue $l$loop_8;
                  covered = covered + 1 | 0;
                  if (inner < q_0 * 1.45 + 14) {
                    near = near + 1 | 0;
                  }
                  var d = (outer - inner) / (outer + inner + 20);
                  if (d > 0.19 && outer > q_0 + 14) {
                    good = good + 1 | 0;
                    if (k_1 >= 8 && !((bits & 1 << (k_1 - 8 | 0)) === 0)) {
                      symmetry = symmetry + 1 | 0;
                    }
                    bits = bits | 1 << k_1;
                  }
                  // Inline function 'kotlin.math.min' call
                  if (Math.min(edge1, edge2) > q_0 + 12) {
                    both = both + 1 | 0;
                  }
                  total = total + unit(this, d / 0.58);
                }
                 while (inductionVariable_9 < dirs);
              if (covered < 12 || good < 9 || near < 9)
                continue $l$loop_9;
              var raw = (0.45 * total + 0.22 * good + 0.14 * both + 0.19 * 2 * symmetry) / dirs;
              var score = raw * (0.7 + 0.3 * near / dirs) * (0.79 + 0.21 * unit(this, (0.26 - dist) / 0.115)) * (0.84 + 0.16 * unit(this, (radii.get_c1px32_k$(ri) / trunk - 0.025) / 0.04));
              if (score > out[12 + side | 0]) {
                out[12 + side | 0] = score;
                out[key] = x_1;
                out[key + 1 | 0] = y_1;
                out[key + 2 | 0] = off;
              }
            }
          }
           while (inductionVariable_8 <= last_6);
      }
       while (inductionVariable_7 <= 1);
    return out;
  };
  protoOf(PoseR2).decide_copoe9_k$ = function (f, p) {
    var tmp;
    if (f.length === 108) {
      var tmp$ret$1;
      $l$block: {
        // Inline function 'kotlin.collections.all' call
        var inductionVariable = 0;
        var last = f.length;
        while (inductionVariable < last) {
          var element = f[inductionVariable];
          inductionVariable = inductionVariable + 1 | 0;
          if (!isFinite(element)) {
            tmp$ret$1 = false;
            break $l$block;
          }
        }
        tmp$ret$1 = true;
      }
      tmp = tmp$ret$1;
    } else {
      tmp = false;
    }
    // Inline function 'kotlin.require' call
    // Inline function 'kotlin.require' call
    if (!tmp) {
      var message = 'Failed requirement.';
      throw IllegalArgumentException_init_$Create$_0(toString_1(message));
    }
    var tmp_0;
    var tmp_1;
    var tmp_2;
    var containsArg = p.minHead_1;
    if (0.15 <= containsArg ? containsArg <= 0.8 : false) {
      var containsArg_0 = p.minBack_1;
      tmp_2 = 0.1 <= containsArg_0 ? containsArg_0 <= 0.75 : false;
    } else {
      tmp_2 = false;
    }
    if (tmp_2) {
      var containsArg_1 = p.eye_1;
      tmp_1 = 0.3 <= containsArg_1 ? containsArg_1 <= 1.8 : false;
    } else {
      tmp_1 = false;
    }
    if (tmp_1) {
      var containsArg_2 = p.tail_1;
      tmp_0 = 0.3 <= containsArg_2 ? containsArg_2 <= 1.8 : false;
    } else {
      tmp_0 = false;
    }
    // Inline function 'kotlin.require' call
    // Inline function 'kotlin.require' call
    if (!tmp_0) {
      var message_0 = 'Failed requirement.';
      throw IllegalArgumentException_init_$Create$_0(toString_1(message_0));
    }
    if (!(f[0] === 0.0)) {
      var tmp4 = listOf_0(['OK', 'SPARSE', 'AXIS', 'SHORT', 'GAP', 'BROAD']);
      // Inline function 'kotlin.collections.getOrElse' call
      var index = numberToInt(f[0]);
      var tmp_3;
      if (0 <= index ? index < tmp4.get_size_woubt6_k$() : false) {
        tmp_3 = tmp4.get_c1px32_k$(index);
      } else {
        tmp_3 = 'UNSAFE';
      }
      var tmp$ret$9 = tmp_3;
      return new Verdict('REVIEW', VOID, VOID, VOID, VOID, VOID, VOID, VOID, VOID, VOID, VOID, tmp$ret$9);
    }
    var tmp_4;
    if (f[9] > 0.21) {
      tmp_4 = true;
    } else {
      var containsArg_3 = f[35];
      tmp_4 = !(0.38 <= containsArg_3 ? containsArg_3 <= 1.37 : false);
    }
    if (tmp_4)
      return new Verdict('REVIEW', VOID, VOID, VOID, VOID, VOID, VOID, VOID, VOID, VOID, VOID, 'CURVED');
    var neg = f[12] * (1 - 0.54 * f[20]);
    var pos = f[13] * (1 - 0.54 * f[21]);
    var tmp_5 = sat(this, (pos - neg) / 0.3);
    // Inline function 'kotlin.math.max' call
    var tmp$ret$10 = Math.max(pos, neg);
    var eye = tmp_5 * unit(this, (tmp$ret$10 - 0.4) / 0.3);
    var fan = sat(this, f[20] - f[21]) * (f[32] > 0 ? 0.7 : 1.0);
    var shoulder = sat(this, (f[27] - f[26]) / 0.34);
    var e = 0.6 * p.eye_1 * eye;
    var t = 0.63 * p.tail_1 * fan;
    var m = 0.16 * shoulder;
    var vote = sat(this, e + t + m);
    var tmp_6;
    // Inline function 'kotlin.math.abs' call
    if (Math.abs(fan) < 0.24) {
      var tmp_7;
      // Inline function 'kotlin.math.max' call
      if (Math.max(pos, neg) < 0.745) {
        tmp_7 = true;
      } else {
        // Inline function 'kotlin.math.abs' call
        tmp_7 = Math.abs(eye) < 0.44;
      }
      tmp_6 = tmp_7;
    } else {
      tmp_6 = false;
    }
    var weakSolo = tmp_6;
    var tmp_8;
    var tmp_9;
    if (eye * fan < 0) {
      // Inline function 'kotlin.math.abs' call
      tmp_9 = Math.abs(eye) > 0.63;
    } else {
      tmp_9 = false;
    }
    if (tmp_9) {
      // Inline function 'kotlin.math.abs' call
      tmp_8 = Math.abs(fan) > 0.55;
    } else {
      tmp_8 = false;
    }
    var conflict = tmp_8;
    // Inline function 'kotlin.math.sign' call
    var tmp$ret$16 = sign(vote);
    var h = numberToInt(tmp$ret$16);
    var tmp_10;
    var tmp_11;
    if (conflict || weakSolo) {
      tmp_11 = true;
    } else {
      // Inline function 'kotlin.math.abs' call
      tmp_11 = Math.abs(vote) < p.minHead_1;
    }
    if (tmp_11) {
      tmp_10 = true;
    } else {
      // Inline function 'kotlin.math.abs' call
      var tmp19 = Math.abs(eye);
      // Inline function 'kotlin.math.abs' call
      // Inline function 'kotlin.math.max' call
      var b = Math.abs(fan);
      tmp_10 = Math.max(tmp19, b) < 0.27;
    }
    if (tmp_10) {
      // Inline function 'kotlin.math.abs' call
      var tmp$ret$21 = Math.abs(vote);
      return new Verdict('REVIEW', VOID, VOID, VOID, tmp$ret$21, VOID, e, t, m, VOID, VOID, conflict ? 'HEAD_CONFLICT' : 'HEAD_WEAK');
    }
    var off = h > 0 ? f[19] : f[16];
    var tmp_12;
    if (h * eye > 0.11) {
      var tmp_13 = sat(this, off / 0.17);
      // Inline function 'kotlin.math.abs' call
      var tmp$ret$22 = Math.abs(eye);
      tmp_12 = tmp_13 * unit(this, (tmp$ret$22 - 0.1) / 0.5);
    } else {
      tmp_12 = 0.0;
    }
    var iris = tmp_12;
    var face = h > 0 ? f[34] : f[33];
    var mid = sat(this, f[10] / 0.15) * unit(this, (f[11] - 0.48) / 0.37);
    var skin = sat(this, 0.62 * mid + 0.38 * sat(this, face / 0.15));
    var dorsal = sat(this, iris * 0.58 + skin * 0.6);
    var tmp_14;
    var tmp_15;
    if (iris * skin < 0) {
      // Inline function 'kotlin.math.abs' call
      tmp_15 = Math.abs(iris) > 0.54;
    } else {
      tmp_15 = false;
    }
    if (tmp_15) {
      // Inline function 'kotlin.math.abs' call
      tmp_14 = Math.abs(skin) > 0.52;
    } else {
      tmp_14 = false;
    }
    var uncertain = tmp_14;
    var tmp_16;
    if (uncertain) {
      tmp_16 = true;
    } else {
      // Inline function 'kotlin.math.abs' call
      tmp_16 = Math.abs(dorsal) < p.minBack_1;
    }
    if (tmp_16) {
      // Inline function 'kotlin.math.abs' call
      var tmp_17 = Math.abs(vote);
      // Inline function 'kotlin.math.abs' call
      var tmp$ret$27 = Math.abs(dorsal);
      return new Verdict('HEAD_ONLY', h, 0, null, tmp_17, tmp$ret$27, e, t, m, iris * 0.58, skin * 0.6, uncertain ? 'BACK_CONFLICT' : 'BACK_WEAK');
    }
    // Inline function 'kotlin.math.sign' call
    var tmp$ret$28 = sign(dorsal);
    var d = numberToInt(tmp$ret$28);
    var tmp29 = -f[4] * (-d | 0);
    // Inline function 'kotlin.math.atan2' call
    var x = f[3] * (-d | 0);
    var turn = Math.atan2(tmp29, x);
    // Inline function 'kotlin.math.abs' call
    var tmp_18 = Math.abs(vote);
    // Inline function 'kotlin.math.abs' call
    var tmp$ret$31 = Math.abs(dorsal);
    return new Verdict('TURN', h, d, turn, tmp_18, tmp$ret$31, e, t, m, iris * 0.58, skin * 0.6, 'EVIDENCE_OK');
  };
  protoOf(PoseR2).decide$default_sgp7ek_k$ = function (f, p, $super) {
    p = p === VOID ? new Config() : p;
    return $super === VOID ? this.decide_copoe9_k$(f, p) : $super.decide_copoe9_k$.call(this, f, p);
  };
  var PoseR2_instance;
  function PoseR2_getInstance() {
    return PoseR2_instance;
  }
  function Result(route, why, h, d, turn, sh, sd, parts, profile) {
    h = h === VOID ? 0 : h;
    d = d === VOID ? 0 : d;
    turn = turn === VOID ? null : turn;
    sh = sh === VOID ? 0.0 : sh;
    sd = sd === VOID ? null : sd;
    parts = parts === VOID ? new Float64Array(10) : parts;
    profile = profile === VOID ? 'NA' : profile;
    this.route_1 = route;
    this.why_1 = why;
    this.h_1 = h;
    this.d_1 = d;
    this.turn_1 = turn;
    this.sh_1 = sh;
    this.sd_1 = sd;
    this.parts_1 = parts;
    this.profile_1 = profile;
  }
  protoOf(Result).copy_fsu80_k$ = function (route, why, h, d, turn, sh, sd, parts, profile) {
    return new Result(route, why, h, d, turn, sh, sd, parts, profile);
  };
  protoOf(Result).copy$default_hswmhx_k$ = function (route, why, h, d, turn, sh, sd, parts, profile, $super) {
    route = route === VOID ? this.route_1 : route;
    why = why === VOID ? this.why_1 : why;
    h = h === VOID ? this.h_1 : h;
    d = d === VOID ? this.d_1 : d;
    turn = turn === VOID ? this.turn_1 : turn;
    sh = sh === VOID ? this.sh_1 : sh;
    sd = sd === VOID ? this.sd_1 : sd;
    parts = parts === VOID ? this.parts_1 : parts;
    profile = profile === VOID ? this.profile_1 : profile;
    return $super === VOID ? this.copy_fsu80_k$(route, why, h, d, turn, sh, sd, parts, profile) : $super.copy_fsu80_k$.call(this, route, why, h, d, turn, sh, sd, parts, profile);
  };
  protoOf(Result).toString = function () {
    return 'Result(route=' + this.route_1 + ', why=' + this.why_1 + ', h=' + this.h_1 + ', d=' + this.d_1 + ', turn=' + this.turn_1 + ', sh=' + this.sh_1 + ', sd=' + this.sd_1 + ', parts=' + toString_1(this.parts_1) + ', profile=' + this.profile_1 + ')';
  };
  protoOf(Result).hashCode = function () {
    var result = getStringHashCode(this.route_1);
    result = imul(result, 31) + getStringHashCode(this.why_1) | 0;
    result = imul(result, 31) + this.h_1 | 0;
    result = imul(result, 31) + this.d_1 | 0;
    result = imul(result, 31) + (this.turn_1 == null ? 0 : getNumberHashCode(this.turn_1)) | 0;
    result = imul(result, 31) + getNumberHashCode(this.sh_1) | 0;
    result = imul(result, 31) + (this.sd_1 == null ? 0 : getNumberHashCode(this.sd_1)) | 0;
    result = imul(result, 31) + hashCode(this.parts_1) | 0;
    result = imul(result, 31) + getStringHashCode(this.profile_1) | 0;
    return result;
  };
  protoOf(Result).equals = function (other) {
    if (this === other)
      return true;
    if (!(other instanceof Result))
      return false;
    var tmp0_other_with_cast = other instanceof Result ? other : THROW_CCE();
    if (!(this.route_1 === tmp0_other_with_cast.route_1))
      return false;
    if (!(this.why_1 === tmp0_other_with_cast.why_1))
      return false;
    if (!(this.h_1 === tmp0_other_with_cast.h_1))
      return false;
    if (!(this.d_1 === tmp0_other_with_cast.d_1))
      return false;
    if (!equals(this.turn_1, tmp0_other_with_cast.turn_1))
      return false;
    if (!equals(this.sh_1, tmp0_other_with_cast.sh_1))
      return false;
    if (!equals(this.sd_1, tmp0_other_with_cast.sd_1))
      return false;
    if (!equals(this.parts_1, tmp0_other_with_cast.parts_1))
      return false;
    if (!(this.profile_1 === tmp0_other_with_cast.profile_1))
      return false;
    return true;
  };
  function clip($this, _this__u8e3s4) {
    return coerceIn_0(_this__u8e3s4, -1.0, 1.0);
  }
  function unit_0($this, _this__u8e3s4) {
    return coerceIn_0(_this__u8e3s4, 0.0, 1.0);
  }
  function mid_0($this, x) {
    return x.isEmpty_y1axqb_k$() ? 0.0 : sorted(x).get_c1px32_k$(x.get_size_woubt6_k$() / 2 | 0);
  }
  function Spot(x, y, score, off, r) {
    this.x_1 = x;
    this.y_1 = y;
    this.score_1 = score;
    this.off_1 = off;
    this.r_1 = r;
  }
  protoOf(Spot).copy_6a8uxb_k$ = function (x, y, score, off, r) {
    return new Spot(x, y, score, off, r);
  };
  protoOf(Spot).copy$default_khld35_k$ = function (x, y, score, off, r, $super) {
    x = x === VOID ? this.x_1 : x;
    y = y === VOID ? this.y_1 : y;
    score = score === VOID ? this.score_1 : score;
    off = off === VOID ? this.off_1 : off;
    r = r === VOID ? this.r_1 : r;
    return $super === VOID ? this.copy_6a8uxb_k$(x, y, score, off, r) : $super.copy_6a8uxb_k$.call(this, x, y, score, off, r);
  };
  protoOf(Spot).toString = function () {
    return 'Spot(x=' + this.x_1 + ', y=' + this.y_1 + ', score=' + this.score_1 + ', off=' + this.off_1 + ', r=' + this.r_1 + ')';
  };
  protoOf(Spot).hashCode = function () {
    var result = this.x_1;
    result = imul(result, 31) + this.y_1 | 0;
    result = imul(result, 31) + getNumberHashCode(this.score_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.off_1) | 0;
    result = imul(result, 31) + getNumberHashCode(this.r_1) | 0;
    return result;
  };
  protoOf(Spot).equals = function (other) {
    if (this === other)
      return true;
    if (!(other instanceof Spot))
      return false;
    var tmp0_other_with_cast = other instanceof Spot ? other : THROW_CCE();
    if (!(this.x_1 === tmp0_other_with_cast.x_1))
      return false;
    if (!(this.y_1 === tmp0_other_with_cast.y_1))
      return false;
    if (!equals(this.score_1, tmp0_other_with_cast.score_1))
      return false;
    if (!equals(this.off_1, tmp0_other_with_cast.off_1))
      return false;
    if (!equals(this.r_1, tmp0_other_with_cast.r_1))
      return false;
    return true;
  };
  function eyeQuality($this, raw, off, dist) {
    // Inline function 'kotlin.math.abs' call
    var tmp$ret$0 = Math.abs(off);
    var location = (0.36 + 0.64 * unit_0($this, (tmp$ret$0 - 0.038) / 0.124)) * (1 - 0.7 * unit_0($this, (dist - 0.151) / 0.1));
    var tmp = raw * location;
    // Inline function 'kotlin.math.abs' call
    var tmp$ret$1 = Math.abs(off);
    return tmp * (0.74 + 0.26 * unit_0($this, (0.46 - tmp$ret$1) / 0.1));
  }
  function sam$kotlin_Comparator$0(function_0) {
    this.function_1 = function_0;
  }
  protoOf(sam$kotlin_Comparator$0).compare_bczr_k$ = function (a, b) {
    return this.function_1(a, b);
  };
  protoOf(sam$kotlin_Comparator$0).compare = function (a, b) {
    return this.compare_bczr_k$(a, b);
  };
  protoOf(sam$kotlin_Comparator$0).getFunctionDelegate_jtodtf_k$ = function () {
    return this.function_1;
  };
  protoOf(sam$kotlin_Comparator$0).equals = function (other) {
    var tmp;
    if (!(other == null) ? isInterface(other, Comparator) : false) {
      var tmp_0;
      if (!(other == null) ? isInterface(other, FunctionAdapter) : false) {
        tmp_0 = equals(this.getFunctionDelegate_jtodtf_k$(), other.getFunctionDelegate_jtodtf_k$());
      } else {
        tmp_0 = false;
      }
      tmp = tmp_0;
    } else {
      tmp = false;
    }
    return tmp;
  };
  protoOf(sam$kotlin_Comparator$0).hashCode = function () {
    return hashCode(this.getFunctionDelegate_jtodtf_k$());
  };
  function observe$pix(n, light, x, y) {
    var i = roundToInt(x);
    var j = roundToInt(y);
    return (0 <= i ? i < n : false) && (0 <= j ? j < n : false) ? light[imul(j, n) + i | 0] : -1.0;
  }
  function observe$read(cx, nx, ny, cy, n, light, i, b, a) {
    return observe$pix(n, light, cx[i] + b * nx[i] + a * ny[i], cy[i] + b * ny[i] - a * nx[i]);
  }
  function observe$read$default(cx, nx, ny, cy, n, light, i, b, a, $super) {
    b = b === VOID ? 0.0 : b;
    a = a === VOID ? 0.0 : a;
    return observe$read(cx, nx, ny, cy, n, light, i, b, a);
  }
  function observe$extent(trunk, i, cx, nx, ny, cy, n, light, sign) {
    var out = 0;
    var inductionVariable = 0;
    var last = numberToInt(trunk * 1.18);
    if (inductionVariable <= last)
      $l$loop: do {
        var t = inductionVariable;
        inductionVariable = inductionVariable + 1 | 0;
        if (observe$read$default(cx, nx, ny, cy, n, light, i, imul(t, sign)) >= 0)
          out = t;
        else if ((t - out | 0) > 3)
          break $l$loop;
      }
       while (!(t === last));
    return out;
  }
  function observe$diverse(trunk, c) {
    // Inline function 'kotlin.collections.mutableListOf' call
    var selected = ArrayList_init_$Create$();
    // Inline function 'kotlin.collections.sortedByDescending' call
    // Inline function 'kotlin.comparisons.compareByDescending' call
    var tmp = PoseR3$observe$diverse$lambda;
    var tmp$ret$1 = new sam$kotlin_Comparator$0(tmp);
    var _iterator__ex2g4s = sortedWith(c, tmp$ret$1).iterator_jk1svi_k$();
    $l$loop: while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
      var a = _iterator__ex2g4s.next_20eer_k$();
      var tmp$ret$3;
      $l$block_0: {
        // Inline function 'kotlin.collections.none' call
        var tmp_0;
        if (isInterface(selected, Collection)) {
          tmp_0 = selected.isEmpty_y1axqb_k$();
        } else {
          tmp_0 = false;
        }
        if (tmp_0) {
          tmp$ret$3 = true;
          break $l$block_0;
        }
        var _iterator__ex2g4s_0 = selected.iterator_jk1svi_k$();
        while (_iterator__ex2g4s_0.hasNext_bitz1p_k$()) {
          var element = _iterator__ex2g4s_0.next_20eer_k$();
          var tmp0 = element.x_1 - a.x_1 | 0;
          // Inline function 'kotlin.math.hypot' call
          var y = element.y_1 - a.y_1 | 0;
          var tmp_1 = hypot(tmp0, y);
          var tmp2 = 2 * element.r_1;
          // Inline function 'kotlin.math.max' call
          var b = trunk * 0.09;
          if (tmp_1 < Math.max(tmp2, b)) {
            tmp$ret$3 = false;
            break $l$block_0;
          }
        }
        tmp$ret$3 = true;
      }
      if (tmp$ret$3) {
        selected.add_utx5q5_k$(a);
      }
      if (selected.get_size_woubt6_k$() >= 6)
        break $l$loop;
    }
    return selected;
  }
  function observe$at(side, i) {
    return side === 0 ? i : 31 - i | 0;
  }
  function observe$width(widths, trunk, side, i) {
    return (widths[observe$at(side, i - 1 | 0)] + 2 * widths[observe$at(side, i)] + widths[observe$at(side, i + 1 | 0)]) * 0.25 / trunk;
  }
  function PoseR3$observe$lambda(a, b) {
    // Inline function 'kotlin.comparisons.compareValuesBy' call
    var tmp = b.score_1;
    var tmp$ret$1 = a.score_1;
    return compareValues(tmp, tmp$ret$1);
  }
  function PoseR3$observe$diverse$lambda(a, b) {
    // Inline function 'kotlin.comparisons.compareValuesBy' call
    var tmp = b.score_1;
    var tmp$ret$1 = a.score_1;
    return compareValues(tmp, tmp$ret$1);
  }
  function PoseR3() {
    this.VERSION_1 = 'r3.0-lab.1';
    this.K_1 = 32;
    this.SIZE_1 = 176;
  }
  protoOf(PoseR3).observe_u77rpk_k$ = function (p, f) {
    // Inline function 'kotlin.require' call
    // Inline function 'kotlin.require' call
    if (!(p.length === 147456 && f.length === 108)) {
      var message = 'Failed requirement.';
      throw IllegalArgumentException_init_$Create$_0(toString_1(message));
    }
    var z = new Float64Array(176);
    if (!(f[0] === 0.0))
      return z;
    var n = 384;
    var u = f[3];
    var v = f[4];
    var len = f[6] - f[5];
    var trunk = f[7];
    var tmp = 0;
    var tmp_0 = p.length;
    var tmp_1 = new Float64Array(tmp_0);
    while (tmp < tmp_0) {
      var tmp_2 = tmp;
      var c = p[tmp_2];
      tmp_1[tmp_2] = (c >>> 24 | 0) < 130 ? -1.0 : 0.299 * ((c >>> 16 | 0) & 255) + 0.587 * ((c >>> 8 | 0) & 255) + 0.114 * (c & 255);
      tmp = tmp + 1 | 0;
    }
    var light = tmp_1;
    var tmp_3 = 0;
    // Inline function 'kotlin.arrayOfNulls' call
    var tmp_4 = Array(32);
    while (tmp_3 < 32) {
      // Inline function 'kotlin.collections.mutableListOf' call
      tmp_4[tmp_3] = ArrayList_init_$Create$();
      tmp_3 = tmp_3 + 1 | 0;
    }
    var slices = tmp_4;
    var inductionVariable = 0;
    var last = p.length - 1 | 0;
    if (inductionVariable <= last)
      do {
        var i = inductionVariable;
        inductionVariable = inductionVariable + 1 | 0;
        if (light[i] >= 0) {
          var a = (i % n | 0) - f[1];
          var b = (i / n | 0) - f[2];
          // Inline function 'kotlin.math.floor' call
          var x = (a * u + b * v - f[5]) / len * 32;
          var tmp$ret$7 = Math.floor(x);
          var k = numberToInt(tmp$ret$7);
          if (0 <= k ? k < 32 : false) {
            slices[k].add_utx5q5_k$(-a * v + b * u);
          }
        }
      }
       while (inductionVariable <= last);
    var tmp$ret$9;
    $l$block: {
      // Inline function 'kotlin.collections.any' call
      var inductionVariable_0 = 0;
      var last_0 = slices.length;
      while (inductionVariable_0 < last_0) {
        var element = slices[inductionVariable_0];
        inductionVariable_0 = inductionVariable_0 + 1 | 0;
        if (element.get_size_woubt6_k$() < 3) {
          tmp$ret$9 = true;
          break $l$block;
        }
      }
      tmp$ret$9 = false;
    }
    if (tmp$ret$9)
      return z;
    var tmp_5 = 0;
    var tmp_6 = new Float64Array(32);
    while (tmp_5 < 32) {
      var tmp_7 = tmp_5;
      var a_0 = slices[tmp_7];
      sort_1(a_0);
      var q = numberToInt(a_0.get_size_woubt6_k$() * 0.11);
      tmp_6[tmp_7] = (a_0.get_c1px32_k$(q) + a_0.get_c1px32_k$(get_lastIndex_1(a_0) - q | 0) + 2 * a_0.get_c1px32_k$(a_0.get_size_woubt6_k$() / 2 | 0)) / 4;
      tmp_5 = tmp_5 + 1 | 0;
    }
    var center = tmp_6;
    var cx = new Float64Array(32);
    var cy = new Float64Array(32);
    var nx = new Float64Array(32);
    var ny = new Float64Array(32);
    var widths = new Float64Array(32);
    var asym = new Float64Array(32);
    // Inline function 'kotlin.collections.mutableListOf' call
    var shade = ArrayList_init_$Create$();
    var tmp_8 = 0;
    var tmp_9 = new Float64Array(32);
    while (tmp_8 < 32) {
      var tmp_10 = tmp_8;
      var total = 0.0;
      var den = 0;
      var inductionVariable_1 = -2;
      if (inductionVariable_1 <= 2)
        do {
          var j = inductionVariable_1;
          inductionVariable_1 = inductionVariable_1 + 1 | 0;
          var w = 3 - abs(j) | 0;
          total = total + w * center[coerceIn(tmp_10 + j | 0, 0, 31)];
          den = den + w | 0;
        }
         while (inductionVariable_1 <= 2);
      tmp_9[tmp_10] = total / den;
      tmp_8 = tmp_8 + 1 | 0;
    }
    var smooth = tmp_9;
    var inductionVariable_2 = 0;
    if (inductionVariable_2 < 32)
      do {
        var i_0 = inductionVariable_2;
        inductionVariable_2 = inductionVariable_2 + 1 | 0;
        var s = f[5] + (i_0 + 0.5) * len / 32;
        var b_0 = smooth[i_0];
        // Inline function 'kotlin.math.max' call
        var a_1 = i_0 - 2 | 0;
        var l = Math.max(a_1, 0);
        // Inline function 'kotlin.math.min' call
        var a_2 = i_0 + 2 | 0;
        var r = Math.min(a_2, 31);
        var m = coerceIn_0((smooth[r] - smooth[l]) * 32 / ((r - l | 0) * len), -0.83, 0.83);
        var tmp_11 = -v - m * u;
        // Inline function 'kotlin.math.sqrt' call
        var x_0 = 1 + m * m;
        nx[i_0] = tmp_11 / Math.sqrt(x_0);
        var tmp_12 = u - m * v;
        // Inline function 'kotlin.math.sqrt' call
        var x_1 = 1 + m * m;
        ny[i_0] = tmp_12 / Math.sqrt(x_1);
        cx[i_0] = f[1] + s * u - b_0 * v;
        cy[i_0] = f[2] + s * v + b_0 * u;
        var lo = observe$extent(trunk, i_0, cx, nx, ny, cy, n, light, -1);
        var hi = observe$extent(trunk, i_0, cx, nx, ny, cy, n, light, 1);
        var shift = coerceIn_0((hi - lo) * 0.5, -trunk * 0.14, trunk * 0.14);
        // Inline function 'kotlin.math.max' call
        var b_1 = lo + hi + 1;
        widths[i_0] = Math.max(1.0, b_1);
        asym[i_0] = (hi - lo) / trunk;
        cx[i_0] = cx[i_0] + shift * nx[i_0];
        cy[i_0] = cy[i_0] + shift * ny[i_0];
        z[48 + imul(4, i_0) | 0] = cx[i_0];
        z[49 + imul(4, i_0) | 0] = cy[i_0];
        z[50 + imul(4, i_0) | 0] = widths[i_0] * nx[i_0];
        z[51 + imul(4, i_0) | 0] = widths[i_0] * ny[i_0];
        if (5 <= i_0 ? i_0 <= 26 : false) {
          // Inline function 'kotlin.collections.mutableListOf' call
          var contrasts = ArrayList_init_$Create$();
          var inductionVariable_3 = 3;
          if (inductionVariable_3 <= 8)
            do {
              var k_0 = inductionVariable_3;
              inductionVariable_3 = inductionVariable_3 + 1 | 0;
              var t = widths[i_0] * k_0 / 20;
              var l0 = observe$read$default(cx, nx, ny, cy, n, light, i_0, -t);
              var h0 = observe$read$default(cx, nx, ny, cy, n, light, i_0, t);
              // Inline function 'kotlin.math.min' call
              if (Math.min(l0, h0) >= 0) {
                contrasts.add_utx5q5_k$((l0 - h0) / (l0 + h0 + 30));
              }
            }
             while (inductionVariable_3 <= 8);
          if (contrasts.get_size_woubt6_k$() >= 4) {
            shade.add_utx5q5_k$(mid_0(this, contrasts));
          }
        }
      }
       while (inductionVariable_2 < 32);
    z[0] = 1.0;
    z[1] = mid_0(this, shade);
    var tmp$ret$20;
    $l$block_0: {
      // Inline function 'kotlin.collections.count' call
      var tmp_13;
      if (isInterface(shade, Collection)) {
        tmp_13 = shade.isEmpty_y1axqb_k$();
      } else {
        tmp_13 = false;
      }
      if (tmp_13) {
        tmp$ret$20 = 0;
        break $l$block_0;
      }
      var count = 0;
      var _iterator__ex2g4s = shade.iterator_jk1svi_k$();
      while (_iterator__ex2g4s.hasNext_bitz1p_k$()) {
        var element_0 = _iterator__ex2g4s.next_20eer_k$();
        if (element_0 * z[1] > 0) {
          count = count + 1 | 0;
          checkCountOverflow(count);
        }
      }
      tmp$ret$20 = count;
    }
    z[2] = tmp$ret$20 / 22.0;
    var inductionVariable_4 = 7;
    if (inductionVariable_4 <= 23)
      do {
        var i_1 = inductionVariable_4;
        inductionVariable_4 = inductionVariable_4 + 1 | 0;
        var q_0 = asym[i_1];
        var tmp_14 = widths[i_1];
        var tmp17 = widths[i_1 - 2 | 0];
        // Inline function 'kotlin.math.min' call
        var b_2 = widths[i_1 + 2 | 0];
        var step = (tmp_14 - Math.min(tmp17, b_2)) / trunk;
        if (step > 0.04 && q_0 * asym[i_1 + 1 | 0] > 0) {
          z[3] = z[3] + q_0 * step;
        }
      }
       while (inductionVariable_4 <= 23);
    z[3] = clip(this, z[3] * 2);
    var tmp_15 = 0;
    // Inline function 'kotlin.arrayOfNulls' call
    var tmp_16 = Array(12);
    while (tmp_15 < 12) {
      var tmp_17 = tmp_15;
      var a_3 = tmp_17 * 3.141592653589793 / 6;
      // Inline function 'kotlin.math.cos' call
      var tmp_18 = Math.cos(a_3);
      // Inline function 'kotlin.math.sin' call
      var tmp$ret$25 = Math.sin(a_3);
      // Inline function 'kotlin.doubleArrayOf' call
      tmp_16[tmp_17] = new Float64Array([tmp_18, tmp$ret$25]);
      tmp_15 = tmp_15 + 1 | 0;
    }
    var offsets = tmp_16;
    var tmp_19 = 0;
    // Inline function 'kotlin.arrayOfNulls' call
    var tmp_20 = Array(3);
    while (tmp_19 < 3) {
      // Inline function 'kotlin.collections.mutableListOf' call
      tmp_20[tmp_19] = ArrayList_init_$Create$();
      tmp_19 = tmp_19 + 1 | 0;
    }
    var spots = tmp_20;
    // Inline function 'kotlin.collections.mutableListOf' call
    var radii = ArrayList_init_$Create$();
    // Inline function 'kotlin.math.max' call
    var b_3 = 0.026 * trunk;
    var radius = Math.max(1.65, b_3);
    $l$loop: while (true) {
      var tmp_21 = radius;
      var tmp26 = len * 0.046;
      // Inline function 'kotlin.math.min' call
      var b_4 = trunk * 0.16;
      if (!(tmp_21 < Math.min(tmp26, b_4))) {
        break $l$loop;
      }
      radii.add_utx5q5_k$(radius);
      radius = radius * 1.4;
    }
    var inductionVariable_5 = 3;
    var last_1 = getProgressionLastElement(3, 380, 2);
    if (inductionVariable_5 <= last_1)
      do {
        var y = inductionVariable_5;
        inductionVariable_5 = inductionVariable_5 + 2 | 0;
        var inductionVariable_6 = 3;
        var last_2 = getProgressionLastElement(3, 380, 2);
        if (inductionVariable_6 <= last_2)
          $l$loop_3: do {
            var x_2 = inductionVariable_6;
            inductionVariable_6 = inductionVariable_6 + 2 | 0;
            var q_1 = light[imul(y, n) + x_2 | 0];
            if (!(0.0 <= q_1 ? q_1 <= 158.0 : false))
              continue $l$loop_3;
            var t_0 = ((x_2 - f[1]) * u + (y - f[2]) * v - f[5]) / len;
            if (!(0.025 <= t_0 ? t_0 <= 0.975 : false))
              continue $l$loop_3;
            // Inline function 'kotlin.math.min' call
            var b_5 = 1 - t_0;
            var dist = Math.min(t_0, b_5);
            var side = dist > 0.256 ? 2 : t_0 > 0.5 ? 1 : 0;
            if (side === 2 && (!((x_2 % 4 | 0) === 1) || !((y % 4 | 0) === 1)))
              continue $l$loop_3;
            var i_2 = numberToInt(t_0 * 32);
            var off = ((x_2 - cx[i_2]) * nx[i_2] + (y - cy[i_2]) * ny[i_2]) / widths[i_2];
            // Inline function 'kotlin.math.abs' call
            if (Math.abs(off) > 0.46)
              continue $l$loop_3;
            var top = 0.0;
            var best = 0.0;
            var _iterator__ex2g4s_0 = radii.iterator_jk1svi_k$();
            $l$loop_5: while (_iterator__ex2g4s_0.hasNext_bitz1p_k$()) {
              var r_0 = _iterator__ex2g4s_0.next_20eer_k$();
              var cnt = 0;
              var bright = 0;
              var flat = 0;
              var sum = 0.0;
              var rim = 0.0;
              var inductionVariable_7 = 0;
              var last_3 = offsets.length;
              $l$loop_4: while (inductionVariable_7 < last_3) {
                var a_4 = offsets[inductionVariable_7];
                inductionVariable_7 = inductionVariable_7 + 1 | 0;
                var dx = a_4[0] * r_0;
                var dy = a_4[1] * r_0;
                var inner = observe$pix(n, light, x_2 + 0.52 * dx, y + 0.52 * dy);
                var ring = observe$pix(n, light, x_2 + 1.55 * dx, y + 1.55 * dy);
                var outer = observe$pix(n, light, x_2 + 2.22 * dx, y + 2.22 * dy);
                if (inner < 0 || ring < 0)
                  continue $l$loop_4;
                cnt = cnt + 1 | 0;
                // Inline function 'kotlin.math.abs' call
                var x_3 = inner - q_1;
                if (Math.abs(x_3) < 25) {
                  flat = flat + 1 | 0;
                }
                var diff = ring - (q_1 + inner) * 0.5;
                if (diff > 19) {
                  bright = bright + 1 | 0;
                }
                sum = sum + unit_0(this, diff / (0.53 * ring + 18));
                if (outer >= 0)
                  rim = rim + unit_0(this, (ring - outer) / 39);
              }
              if (cnt < 9 || bright < 7 || flat < 5)
                continue $l$loop_5;
              var a_5 = (0.45 * sum + 0.25 * bright + 0.18 * flat + 0.12 * rim) / 12;
              if (a_5 > top) {
                top = a_5;
                best = r_0;
              }
            }
            if (top > 0.34) {
              spots[side].add_utx5q5_k$(new Spot(x_2, y, top, off, best));
            }
          }
           while (!(x_2 === last_2));
      }
       while (!(y === last_1));
    var middle = observe$diverse(trunk, spots[2]);
    // Inline function 'kotlin.collections.sumOf' call
    var sum_0 = 0;
    var _iterator__ex2g4s_1 = middle.iterator_jk1svi_k$();
    while (_iterator__ex2g4s_1.hasNext_bitz1p_k$()) {
      var element_1 = _iterator__ex2g4s_1.next_20eer_k$();
      var tmp_22 = sum_0;
      sum_0 = tmp_22 + unit_0(PoseR3_instance, (element_1.score_1 - 0.43) / 0.31);
    }
    z[4] = sum_0 / 6;
    // Inline function 'kotlin.collections.count' call
    var count_0 = 0;
    var inductionVariable_8 = 0;
    var last_4 = widths.length;
    while (inductionVariable_8 < last_4) {
      var element_2 = widths[inductionVariable_8];
      inductionVariable_8 = inductionVariable_8 + 1 | 0;
      if (element_2 >= trunk * 0.09) {
        count_0 = count_0 + 1 | 0;
      }
    }
    z[5] = count_0 / 32;
    var inductionVariable_9 = 0;
    if (inductionVariable_9 <= 1)
      do {
        var side_0 = inductionVariable_9;
        inductionVariable_9 = inductionVariable_9 + 1 | 0;
        var j_0 = 6 + imul(21, side_0) | 0;
        var tmp36 = numberRangeToNumber(3, 8);
        var tmp$ret$41;
        $l$block_2: {
          // Inline function 'kotlin.collections.minByOrNull' call
          var iterator = tmp36.iterator_jk1svi_k$();
          if (!iterator.hasNext_bitz1p_k$()) {
            tmp$ret$41 = null;
            break $l$block_2;
          }
          var minElem = iterator.next_20eer_k$();
          if (!iterator.hasNext_bitz1p_k$()) {
            tmp$ret$41 = minElem;
            break $l$block_2;
          }
          var it = minElem;
          var minValue = observe$width(widths, trunk, side_0, it);
          do {
            var e = iterator.next_20eer_k$();
            var v_0 = observe$width(widths, trunk, side_0, e);
            if (compareTo(minValue, v_0) > 0) {
              minElem = e;
              minValue = v_0;
            }
          }
           while (iterator.hasNext_bitz1p_k$());
          tmp$ret$41 = minElem;
        }
        var neck = ensureNotNull(tmp$ret$41);
        var waist = observe$width(widths, trunk, side_0, neck);
        // Inline function 'kotlin.math.max' call
        var b_6 = neck - 2 | 0;
        var tmp$ret$44 = Math.max(1, b_6);
        // Inline function 'kotlin.collections.maxOf' call
        var iterator_0 = numberRangeToNumber(1, tmp$ret$44).iterator_jk1svi_k$();
        if (!iterator_0.hasNext_bitz1p_k$())
          throw NoSuchElementException_init_$Create$();
        var it_0 = iterator_0.next_20eer_k$();
        var maxValue = observe$width(widths, trunk, side_0, it_0);
        while (iterator_0.hasNext_bitz1p_k$()) {
          var it_1 = iterator_0.next_20eer_k$();
          var v_1 = observe$width(widths, trunk, side_0, it_1);
          // Inline function 'kotlin.comparisons.maxOf' call
          var a_6 = maxValue;
          maxValue = Math.max(a_6, v_1);
        }
        var tip = maxValue;
        // Inline function 'kotlin.math.max' call
        var tmp$ret$49 = Math.max(0.05, waist);
        z[j_0] = unit_0(this, (tip / tmp$ret$49 - 1.035) / 0.39) * unit_0(this, (0.94 - waist) / 0.41) * unit_0(this, (observe$width(widths, trunk, side_0, 11) - waist) / 0.31);
        z[j_0 + 1 | 0] = observe$at(side_0, neck);
        var gill = 0.0;
        var gi = 0;
        var inductionVariable_10 = 5;
        if (inductionVariable_10 <= 10)
          do {
            var k_1 = inductionVariable_10;
            inductionVariable_10 = inductionVariable_10 + 1 | 0;
            var i_3 = observe$at(side_0, k_1);
            var strength = 0.0;
            var cnt_0 = 0;
            var inductionVariable_11 = -5;
            if (inductionVariable_11 <= 5)
              $l$loop_6: do {
                var a_7 = inductionVariable_11;
                inductionVariable_11 = inductionVariable_11 + 1 | 0;
                var b_7 = a_7 * widths[i_3] / 15;
                var off_0 = imul(imul(-(side_0 === 0 ? 1 : -1) | 0, a_7), a_7) * trunk * 0.003;
                var l_0 = observe$read(cx, nx, ny, cy, n, light, i_3, b_7, off_0 - trunk * 0.035);
                var r_1 = observe$read(cx, nx, ny, cy, n, light, i_3, b_7, off_0 + trunk * 0.035);
                var c_0 = observe$read(cx, nx, ny, cy, n, light, i_3, b_7, off_0);
                // Inline function 'kotlin.math.min' call
                // Inline function 'kotlin.math.min' call
                var a_8 = Math.min(l_0, r_1);
                if (Math.min(a_8, c_0) < 0)
                  continue $l$loop_6;
                var tmp_23 = strength;
                // Inline function 'kotlin.math.abs' call
                var x_4 = l_0 - r_1;
                var tmp53 = Math.abs(x_4) * 0.52;
                // Inline function 'kotlin.math.min' call
                // Inline function 'kotlin.math.max' call
                var b_8 = Math.min(l_0, r_1) - c_0;
                var tmp$ret$54 = Math.max(tmp53, b_8);
                strength = tmp_23 + unit_0(this, (tmp$ret$54 - 9) / 38);
                cnt_0 = cnt_0 + 1 | 0;
              }
               while (inductionVariable_11 <= 5);
            if (cnt_0 >= 8 && strength / 11 > gill) {
              gill = strength / 11;
              gi = i_3;
            }
          }
           while (inductionVariable_10 <= 10);
        z[j_0 + 2 | 0] = gill;
        z[j_0 + 3 | 0] = gi;
        // Inline function 'kotlin.math.max' call
        var b_9 = trunk * 0.038;
        var a_9 = Math.max(1.5, b_9);
        var inductionVariable_12 = 0;
        if (inductionVariable_12 <= 3)
          do {
            var k_2 = inductionVariable_12;
            inductionVariable_12 = inductionVariable_12 + 1 | 0;
            var inductionVariable_13 = -3;
            if (inductionVariable_13 <= 3)
              do {
                var b_10 = inductionVariable_13;
                inductionVariable_13 = inductionVariable_13 + 1 | 0;
                var i_4 = observe$at(side_0, k_2);
                var v0 = b_10 * widths[i_4] / 13;
                var l_1 = observe$read$default(cx, nx, ny, cy, n, light, i_4, v0 - a_9);
                var r_2 = observe$read$default(cx, nx, ny, cy, n, light, i_4, v0 + a_9);
                var q_2 = observe$read$default(cx, nx, ny, cy, n, light, i_4, v0);
                // Inline function 'kotlin.math.min' call
                // Inline function 'kotlin.math.min' call
                var a_10 = Math.min(l_1, r_2);
                if (Math.min(a_10, q_2) >= 0) {
                  var _index_0__fvwizt = j_0 + 4 | 0;
                  var tmp_24 = z[_index_0__fvwizt];
                  // Inline function 'kotlin.math.min' call
                  var tmp$ret$58 = Math.min(l_1, r_2);
                  z[_index_0__fvwizt] = tmp_24 + unit_0(this, (tmp$ret$58 - q_2 - 12) / 52) / 6;
                }
              }
               while (inductionVariable_13 <= 3);
          }
           while (inductionVariable_12 <= 3);
        z[j_0 + 4 | 0] = unit_0(this, z[j_0 + 4 | 0]);
        var across = 0.0;
        var along = 0.0;
        var samples = 0;
        var inductionVariable_14 = 1;
        if (inductionVariable_14 <= 5)
          do {
            var k_3 = inductionVariable_14;
            inductionVariable_14 = inductionVariable_14 + 1 | 0;
            var inductionVariable_15 = -5;
            if (inductionVariable_15 <= 5)
              $l$loop_7: do {
                var b_11 = inductionVariable_15;
                inductionVariable_15 = inductionVariable_15 + 1 | 0;
                var i_5 = observe$at(side_0, k_3);
                var off_1 = b_11 * widths[i_5] / 16;
                var l_2 = observe$read$default(cx, nx, ny, cy, n, light, i_5, off_1 - a_9);
                var r_3 = observe$read$default(cx, nx, ny, cy, n, light, i_5, off_1 + a_9);
                var p0 = observe$read(cx, nx, ny, cy, n, light, i_5, off_1, -a_9);
                var p1 = observe$read(cx, nx, ny, cy, n, light, i_5, off_1, a_9);
                // Inline function 'kotlin.math.min' call
                var tmp67 = Math.min(l_2, r_3);
                // Inline function 'kotlin.math.min' call
                // Inline function 'kotlin.math.min' call
                var b_12 = Math.min(p0, p1);
                if (Math.min(tmp67, b_12) < 0)
                  continue $l$loop_7;
                var tmp_25 = across;
                // Inline function 'kotlin.math.abs' call
                var x_5 = l_2 - r_3;
                across = tmp_25 + Math.abs(x_5);
                var tmp_26 = along;
                // Inline function 'kotlin.math.abs' call
                var x_6 = p0 - p1;
                along = tmp_26 + Math.abs(x_6);
                samples = samples + 1 | 0;
              }
               while (inductionVariable_15 <= 5);
          }
           while (inductionVariable_14 <= 5);
        if (samples >= 25) {
          z[j_0 + 5 | 0] = unit_0(this, (across - along) / (across + along + 200) * 2.8);
        }
        // Inline function 'kotlin.collections.map' call
        var this_0 = observe$diverse(trunk, spots[side_0]);
        // Inline function 'kotlin.collections.mapTo' call
        var destination = ArrayList_init_$Create$_0(collectionSizeOrDefault(this_0, 10));
        var _iterator__ex2g4s_2 = this_0.iterator_jk1svi_k$();
        while (_iterator__ex2g4s_2.hasNext_bitz1p_k$()) {
          var item = _iterator__ex2g4s_2.next_20eer_k$();
          // Inline function 'kotlin.math.abs' call
          var x_7 = (item.x_1 - f[1]) * u + (item.y_1 - f[2]) * v - f[5 + side_0 | 0];
          var dist_0 = Math.abs(x_7) / len;
          var score = eyeQuality(PoseR3_instance, item.score_1, item.off_1, dist_0) * (1 - 0.34 * z[4]);
          var tmp$ret$65 = item.copy$default_khld35_k$(VOID, VOID, score);
          destination.add_utx5q5_k$(tmp$ret$65);
        }
        // Inline function 'kotlin.collections.sortedByDescending' call
        // Inline function 'kotlin.comparisons.compareByDescending' call
        var tmp_27 = PoseR3$observe$lambda;
        var tmp$ret$68 = new sam$kotlin_Comparator$0(tmp_27);
        var selected = sortedWith(destination, tmp$ret$68);
        var iterator_1 = take_0(selected, 3).iterator_jk1svi_k$();
        var index = 0;
        while (iterator_1.hasNext_bitz1p_k$()) {
          var i_6 = index;
          index = index + 1 | 0;
          var s_0 = iterator_1.next_20eer_k$();
          var k_4 = (j_0 + 6 | 0) + imul(5, i_6) | 0;
          z[k_4] = s_0.score_1;
          z[k_4 + 1 | 0] = s_0.x_1;
          z[k_4 + 2 | 0] = s_0.y_1;
          z[k_4 + 3 | 0] = s_0.off_1;
          z[k_4 + 4 | 0] = s_0.r_1;
        }
      }
       while (inductionVariable_9 <= 1);
    return z;
  };
  protoOf(PoseR3).decide_lx81c_k$ = function (f, z, oldH, oldD, oldWhy, c) {
    var tmp;
    var tmp_0;
    var tmp_1;
    if (f.length === 108) {
      var tmp$ret$1;
      $l$block: {
        // Inline function 'kotlin.collections.all' call
        var inductionVariable = 0;
        var last = f.length;
        while (inductionVariable < last) {
          var element = f[inductionVariable];
          inductionVariable = inductionVariable + 1 | 0;
          if (!isFinite(element)) {
            tmp$ret$1 = false;
            break $l$block;
          }
        }
        tmp$ret$1 = true;
      }
      tmp_1 = tmp$ret$1;
    } else {
      tmp_1 = false;
    }
    if (tmp_1) {
      tmp_0 = z.length === 176;
    } else {
      tmp_0 = false;
    }
    if (tmp_0) {
      var tmp$ret$3;
      $l$block_0: {
        // Inline function 'kotlin.collections.all' call
        var inductionVariable_0 = 0;
        var last_0 = z.length;
        while (inductionVariable_0 < last_0) {
          var element_0 = z[inductionVariable_0];
          inductionVariable_0 = inductionVariable_0 + 1 | 0;
          if (!isFinite(element_0)) {
            tmp$ret$3 = false;
            break $l$block_0;
          }
        }
        tmp$ret$3 = true;
      }
      tmp = tmp$ret$3;
    } else {
      tmp = false;
    }
    // Inline function 'kotlin.require' call
    // Inline function 'kotlin.require' call
    if (!tmp) {
      var message = 'Failed requirement.';
      throw IllegalArgumentException_init_$Create$_0(toString_1(message));
    }
    var base = PoseR2_instance.decide$default_sgp7ek_k$(f);
    if (!(f[0] === 0.0) || base.reason_1 === 'CURVED')
      return new Result('REVIEW', base.reason_1);
    var len = f[6] - f[5];
    var tmp_2;
    if (len < 72 || f[7] < 9) {
      tmp_2 = true;
    } else {
      var tmp5 = f[3];
      // Inline function 'kotlin.math.hypot' call
      var y = f[4];
      // Inline function 'kotlin.math.abs' call
      var x = hypot(tmp5, y) - 1;
      tmp_2 = Math.abs(x) > 0.01;
    }
    if (tmp_2)
      return new Result('REVIEW', 'AXIS');
    var full = z[0] === 1.0;
    if (full && z[5] < 0.75)
      return new Result('REVIEW', 'GAP');
    var thin = len / f[7] > 4.1;
    var profile = thin ? 'SLENDER' : f[9] > 0.075 ? 'BENT' : len / f[7] < 2.65 ? 'DEEP' : 'REGULAR';
    var wings = new Float64Array(2);
    var eyes = new Float64Array(2);
    var offset = new Float64Array(2);
    var parts = new Float64Array(10);
    var inductionVariable_1 = 0;
    if (inductionVariable_1 <= 1)
      do {
        var i = inductionVariable_1;
        inductionVariable_1 = inductionVariable_1 + 1 | 0;
        var j = 6 + imul(21, i) | 0;
        var k = 14 + imul(3, i) | 0;
        wings[i] = full ? 0.68 * f[20 + i | 0] + 0.32 * z[j] : f[20 + i | 0];
        // Inline function 'kotlin.math.abs' call
        var x_0 = (f[k] - f[1]) * f[3] + (f[k + 1 | 0] - f[2]) * f[4] - f[5 + i | 0];
        var dist = Math.abs(x_0) / len;
        var old = eyeQuality(this, f[12 + i | 0], f[k + 2 | 0], dist) * (1 - 0.16 * z[4]);
        var tmp9 = f[k] - z[j + 7 | 0];
        // Inline function 'kotlin.math.hypot' call
        var y_0 = f[k + 1 | 0] - z[j + 8 | 0];
        var match = hypot(tmp9, y_0) < f[7] * 0.09;
        var refined = z[j + 6 | 0] * (match || f[12 + i | 0] < 0.45 ? 1.0 : 1 - 0.43 * z[4]);
        var useNew = refined > old;
        offset[i] = useNew ? z[j + 9 | 0] : f[k + 2 | 0];
        // Inline function 'kotlin.math.max' call
        eyes[i] = Math.max(old, refined) * (1 - 0.7 * wings[i]);
      }
       while (inductionVariable_1 <= 1);
    var edge = f[32] > 0;
    var tmp_3 = clip(this, (eyes[1] - eyes[0]) / 0.43);
    var tmp13 = eyes[0];
    // Inline function 'kotlin.math.max' call
    var b = eyes[1];
    var tmp$ret$12 = Math.max(tmp13, b);
    var e = tmp_3 * unit_0(this, (tmp$ret$12 - 0.29) / 0.35);
    var t = (wings[0] - wings[1]) * (edge ? 0.75 : 1.0);
    parts[0] = 0.66 * c.eye_1 * e;
    parts[1] = 0.72 * c.tail_1 * t;
    parts[2] = (thin ? 0.028 : profile === 'BENT' ? 0.06 : 0.105) * clip(this, (f[27] - f[26]) / 0.34);
    parts[3] = clip(this, (z[29] - z[8]) * 0.17 + (z[31] - z[10]) * 0.13);
    parts[4] = (z[11] - z[32]) * (thin ? 0.12 : 0.084);
    var visual = sum_0(take(parts, 5));
    var tmp_4;
    // Inline function 'kotlin.math.abs' call
    var tmp17 = Math.abs(e);
    // Inline function 'kotlin.math.abs' call
    // Inline function 'kotlin.math.max' call
    var b_0 = Math.abs(t);
    if (Math.max(tmp17, b_0) >= 0.24) {
      tmp_4 = true;
    } else {
      var tmp_5;
      var tmp_6;
      // Inline function 'kotlin.math.abs' call
      var x_1 = parts[4];
      if (Math.abs(x_1) > 0.17) {
        // Inline function 'kotlin.math.abs' call
        var x_2 = parts[3];
        tmp_6 = Math.abs(x_2) > 0.055;
      } else {
        tmp_6 = false;
      }
      if (tmp_6) {
        tmp_5 = parts[4] * parts[3] > 0;
      } else {
        tmp_5 = false;
      }
      tmp_4 = tmp_5;
    }
    var strong = tmp_4;
    var tmp_7;
    var tmp_8;
    if (e * t < 0) {
      // Inline function 'kotlin.math.abs' call
      tmp_8 = Math.abs(e) > 0.57;
    } else {
      tmp_8 = false;
    }
    if (tmp_8) {
      // Inline function 'kotlin.math.abs' call
      tmp_7 = Math.abs(t) > 0.49;
    } else {
      tmp_7 = false;
    }
    var conflict = tmp_7;
    var prior = !(base.head_1 === 0) && (base.head_1 === oldH || base.head_1 * visual > 0.08 || (base.head_1 * visual >= 0 && base.headScore_1 > 0.5)) ? base.head_1 : 0;
    var checkOld = prior === 0 && !(oldH === 0) && !(oldD === 0) && oldH * visual > 0.14 && oldH * t > 0.15 && oldD * f[10] > 0.025 && f[11] > 0.72 && listOf_0(['R1', 'REBIN', 'REBIN_DORSAL']).contains_aljjnj_k$(oldWhy);
    if (!(prior === 0)) {
      // Inline function 'kotlin.math.min' call
      var b_1 = 0.12 + base.headScore_1 * 0.54;
      parts[5] = prior * Math.min(0.37, b_1);
    } else if (checkOld) {
      parts[5] = oldH * 0.17;
    }
    var vote = clip(this, visual + parts[5]);
    // Inline function 'kotlin.math.sign' call
    var tmp$ret$21 = sign(vote);
    var h = numberToInt(tmp$ret$21);
    var tmp_9;
    if (conflict || prior * visual < -0.22 || (imul(oldH, h) < 0 && !(oldD === 0)) || (!strong && prior === 0 && !checkOld)) {
      tmp_9 = true;
    } else {
      // Inline function 'kotlin.math.abs' call
      tmp_9 = Math.abs(vote) < c.minHead_1;
    }
    if (tmp_9) {
      var reason = conflict || prior * visual < -0.22 || (imul(oldH, h) < 0 && !(oldD === 0)) ? 'HEAD_CONFLICT' : 'HEAD_WEAK';
      // Inline function 'kotlin.math.abs' call
      var tmp$ret$23 = Math.abs(vote);
      return new Result('REVIEW', reason, VOID, VOID, VOID, tmp$ret$23, VOID, parts, profile);
    }
    var i_0 = h > 0 ? 1 : 0;
    parts[6] = 0.53 * clip(this, offset[i_0] / 0.17) * unit_0(this, (h * e - 0.08) / 0.54);
    var tone = 0.62 * clip(this, f[10] / 0.15) * unit_0(this, (f[11] - 0.48) / 0.37) + 0.38 * clip(this, f[33 + i_0 | 0] / 0.15);
    var local = clip(this, z[1] / 0.15) * unit_0(this, (z[2] - 0.45) / 0.4);
    parts[7] = 0.62 * (full ? 0.68 * tone + 0.32 * local : tone);
    parts[8] = 0.075 * z[3];
    var skin = parts[7];
    var iris = parts[6];
    var raw = iris + skin + parts[8];
    var rescue = oldH === h && !(oldD === 0) && (oldWhy === 'REBIN_DORSAL' || checkOld) && oldD * raw > 0.055 && oldD * tone > 0.08 && f[11] > 0.66;
    if (rescue) {
      parts[9] = oldD * 0.19;
    } else {
      var tmp_10;
      if (h === base.head_1 && !(base.dorsal_1 === 0) && base.dorsal_1 * raw >= 0 && imul(oldD, base.dorsal_1) >= 0) {
        // Inline function 'kotlin.math.abs' call
        tmp_10 = Math.abs(raw) < 0.32;
      } else {
        tmp_10 = false;
      }
      if (tmp_10) {
        // Inline function 'kotlin.math.min' call
        var b_2 = base.dorsalScore_1 * 0.7;
        var tmp$ret$25 = Math.min(0.28, b_2);
        parts[9] = base.dorsal_1 * tmp$ret$25;
      }
    }
    var dorsal = clip(this, raw + parts[9]);
    var tmp_11;
    var tmp_12;
    var tmp_13;
    if (iris * skin < 0) {
      // Inline function 'kotlin.math.abs' call
      tmp_13 = Math.abs(iris) > 0.3;
    } else {
      tmp_13 = false;
    }
    if (tmp_13) {
      // Inline function 'kotlin.math.abs' call
      tmp_12 = Math.abs(skin) > 0.29;
    } else {
      tmp_12 = false;
    }
    if (tmp_12) {
      tmp_11 = true;
    } else {
      var tmp_14;
      if (oldD * dorsal < 0 && oldH === h) {
        // Inline function 'kotlin.math.abs' call
        tmp_14 = Math.abs(dorsal) > 0.19;
      } else {
        tmp_14 = false;
      }
      tmp_11 = tmp_14;
    }
    var opposed = tmp_11;
    var tmp_15;
    if (opposed) {
      tmp_15 = true;
    } else {
      // Inline function 'kotlin.math.abs' call
      tmp_15 = Math.abs(dorsal) < c.minBack_1;
    }
    if (tmp_15) {
      var tmp_16 = opposed ? 'BACK_CONFLICT' : 'BACK_WEAK';
      // Inline function 'kotlin.math.abs' call
      var tmp_17 = Math.abs(vote);
      // Inline function 'kotlin.math.abs' call
      var tmp$ret$31 = Math.abs(dorsal);
      return new Result('HEAD_ONLY', tmp_16, h, VOID, VOID, tmp_17, tmp$ret$31, parts, profile);
    }
    // Inline function 'kotlin.math.sign' call
    var tmp$ret$32 = sign(dorsal);
    var d = numberToInt(tmp$ret$32);
    var tmp_18 = rescue ? 'RECHECK' : 'CONSENSUS';
    var tmp38 = f[4] * d;
    // Inline function 'kotlin.math.atan2' call
    var x_3 = -f[3] * d;
    var tmp_19 = Math.atan2(tmp38, x_3);
    // Inline function 'kotlin.math.abs' call
    var tmp_20 = Math.abs(vote);
    // Inline function 'kotlin.math.abs' call
    var tmp$ret$35 = Math.abs(dorsal);
    return new Result('TURN', tmp_18, h, d, tmp_19, tmp_20, tmp$ret$35, parts, profile);
  };
  var PoseR3_instance;
  function PoseR3_getInstance() {
    return PoseR3_instance;
  }
  function u($this, _this__u8e3s4) {
    return coerceIn_0(_this__u8e3s4, 0.0, 1.0);
  }
  function decide$width($f, side, k) {
    return $f[36 + (side === 0 ? k : 71 - k | 0) | 0] / $f[7];
  }
  function decide$band($f, s, i, j) {
    // Inline function 'kotlin.collections.sumOf' call
    var sum = 0;
    var progression = numberRangeToNumber(i, j);
    var inductionVariable = progression.first_1;
    var last = progression.last_1;
    if (inductionVariable <= last)
      do {
        var element = inductionVariable;
        inductionVariable = inductionVariable + 1 | 0;
        var tmp = sum;
        var it = element;
        sum = tmp + decide$width($f, s, it);
      }
       while (!(element === last));
    return sum / ((j - i | 0) + 1 | 0);
  }
  function decide$location($f, len, side, x, y) {
    // Inline function 'kotlin.math.abs' call
    var x_0 = (x - $f[1]) * $f[3] + (y - $f[2]) * $f[4] - $f[5 + side | 0];
    return Math.abs(x_0) / len;
  }
  function decide$root($f, s) {
    var plateau = decide$band($f, s, 2, 9);
    // Inline function 'kotlin.collections.maxOf' call
    var iterator = numberRangeToNumber(7, 15).iterator_jk1svi_k$();
    if (!iterator.hasNext_bitz1p_k$())
      throw NoSuchElementException_init_$Create$();
    var it = iterator.next_20eer_k$();
    var maxValue = decide$band($f, s, it + 2 | 0, it + 4 | 0) - decide$band($f, s, it - 2 | 0, it);
    while (iterator.hasNext_bitz1p_k$()) {
      var it_0 = iterator.next_20eer_k$();
      var v = decide$band($f, s, it_0 + 2 | 0, it_0 + 4 | 0) - decide$band($f, s, it_0 - 2 | 0, it_0);
      // Inline function 'kotlin.comparisons.maxOf' call
      var a = maxValue;
      maxValue = Math.max(a, v);
    }
    var rise = maxValue;
    var depth = decide$band($f, s, 15, 19) - plateau;
    var flat = decide$band($f, s, 7, 10) - decide$band($f, s, 1, 4);
    return u(PoseR31_instance, (rise - 0.11) / 0.2) * u(PoseR31_instance, (depth - 0.14) / 0.2) * u(PoseR31_instance, (0.16 - flat) / 0.15) * u(PoseR31_instance, (plateau - 0.31) / 0.18) * u(PoseR31_instance, (0.83 - plateau) / 0.18);
  }
  function decide$taper($f, s) {
    var tmp0 = numberRangeToNumber(2, 15);
    var tmp$ret$0;
    $l$block: {
      // Inline function 'kotlin.collections.count' call
      var tmp;
      if (isInterface(tmp0, Collection)) {
        tmp = tmp0.isEmpty_y1axqb_k$();
      } else {
        tmp = false;
      }
      if (tmp) {
        tmp$ret$0 = 0;
        break $l$block;
      }
      var count = 0;
      var inductionVariable = tmp0.first_1;
      var last = tmp0.last_1;
      if (inductionVariable <= last)
        do {
          var element = inductionVariable;
          inductionVariable = inductionVariable + 1 | 0;
          var it = element;
          if (decide$width($f, s, it) > decide$width($f, s, it - 1 | 0) - 0.018) {
            count = count + 1 | 0;
            checkCountOverflow(count);
          }
        }
         while (!(element === last));
      tmp$ret$0 = count;
    }
    var n = tmp$ret$0;
    return u(PoseR31_instance, (decide$band($f, s, 13, 16) - decide$band($f, s, 1, 3) - 0.19) / 0.25) * u(PoseR31_instance, (n - 9 | 0) / 5.0);
  }
  function PoseR31() {
    this.VERSION_1 = 'r3.1-lab.1';
  }
  protoOf(PoseR31).decide_lx81c_k$ = function (f, z, oldH, oldD, why, c) {
    var raw = PoseR3_instance.decide_lx81c_k$(f, z, oldH, oldD, why, c);
    if (!(f[0] === 0.0) || !(z[0] === 1.0) || raw.profile_1 === 'NA')
      return raw;
    var len = f[6] - f[5];
    if (!(raw.h_1 === 0)) {
      var i = raw.h_1 === 1 ? 1 : 0;
      var a = decide$band(f, i, 1, 7);
      var b = decide$band(f, i, 13, 20);
      var tmp0 = numberRangeToNumber(1, 10);
      var tmp$ret$0;
      $l$block: {
        // Inline function 'kotlin.collections.count' call
        var tmp;
        if (isInterface(tmp0, Collection)) {
          tmp = tmp0.isEmpty_y1axqb_k$();
        } else {
          tmp = false;
        }
        if (tmp) {
          tmp$ret$0 = 0;
          break $l$block;
        }
        var count = 0;
        var inductionVariable = tmp0.first_1;
        var last = tmp0.last_1;
        if (inductionVariable <= last)
          do {
            var element = inductionVariable;
            inductionVariable = inductionVariable + 1 | 0;
            var it = element;
            if (decide$width(f, i, it) < 0.37) {
              count = count + 1 | 0;
              checkCountOverflow(count);
            }
          }
           while (!(element === last));
        tmp$ret$0 = count;
      }
      var narrow = tmp$ret$0;
      var tmp_0;
      if (narrow >= 7 && a < 0.345 && b > a * 1.65) {
        // Inline function 'kotlin.math.abs' call
        var x = decide$band(f, i, 1, 3) - decide$band(f, i, 5, 7);
        tmp_0 = Math.abs(x) < 0.095;
      } else {
        tmp_0 = false;
      }
      var ext = tmp_0;
      var k = 14 + imul(3, i) | 0;
      var j = 6 + imul(21, i) | 0;
      var onTip = decide$location(f, len, i, f[k], f[k + 1 | 0]) < 0.136 || (z[j + 6 | 0] > 0.36 && decide$location(f, len, i, z[j + 7 | 0], z[j + 8 | 0]) < 0.136);
      var tmp_1;
      var tmp_2;
      if (raw.parts_1[6] * raw.parts_1[7] < 0) {
        // Inline function 'kotlin.math.abs' call
        var x_0 = raw.parts_1[7];
        tmp_2 = Math.abs(x_0) > 0.14;
      } else {
        tmp_2 = false;
      }
      if (tmp_2) {
        // Inline function 'kotlin.math.abs' call
        var x_1 = raw.parts_1[6];
        tmp_1 = Math.abs(x_1) > 0.2;
      } else {
        tmp_1 = false;
      }
      var clash = tmp_1;
      var tmp_3;
      if (ext && onTip) {
        var tmp_4;
        if (clash || why === 'BACK_CONFLICT') {
          tmp_4 = true;
        } else {
          var tmp5 = f[20];
          // Inline function 'kotlin.math.max' call
          var b_0 = f[21];
          tmp_4 = Math.max(tmp5, b_0) > 0.47;
        }
        tmp_3 = tmp_4;
      } else {
        tmp_3 = false;
      }
      if (tmp_3) {
        // Inline function 'kotlin.collections.copyOf' call
        // Inline function 'kotlin.js.asDynamic' call
        var p = raw.parts_1.slice();
        p[0] = 0.0;
        p[5] = 0.0;
        var inductionVariable_0 = 6;
        if (inductionVariable_0 <= 9)
          do {
            var jj = inductionVariable_0;
            inductionVariable_0 = inductionVariable_0 + 1 | 0;
            p[jj] = 0.0;
          }
           while (inductionVariable_0 <= 9);
        var sum_1 = sum_0(take(p, 6));
        var known = sum_1 * raw.h_1 >= c.minHead_1 && imul(raw.h_1, oldH) >= 0;
        var tmp_5 = known ? 'HEAD_ONLY' : 'REVIEW';
        var tmp_6 = known ? raw.h_1 : 0;
        // Inline function 'kotlin.math.abs' call
        var tmp$ret$8 = Math.abs(sum_1);
        return raw.copy$default_hswmhx_k$(tmp_5, 'TIP_ATTACHMENT', tmp_6, 0, null, u(this, tmp$ret$8), null, p);
      }
      if (clash || (why === 'BACK_CONFLICT' && raw.parts_1[6] * raw.parts_1[7] < 0)) {
        // Inline function 'kotlin.collections.copyOf' call
        // Inline function 'kotlin.js.asDynamic' call
        var p_0 = raw.parts_1.slice();
        p_0[9] = 0.0;
        // Inline function 'kotlin.math.abs' call
        var x_2 = p_0[6] + p_0[7] + p_0[8];
        var tmp$ret$11 = Math.abs(x_2);
        return raw.copy$default_hswmhx_k$('HEAD_ONLY', 'BACK_CONFLICT', VOID, 0, null, VOID, u(this, tmp$ret$11), p_0);
      }
      if (!(raw.parts_1[9] === 0.0) && !(raw.why_1 === 'RECHECK')) {
        // Inline function 'kotlin.collections.copyOf' call
        // Inline function 'kotlin.js.asDynamic' call
        var p_1 = raw.parts_1.slice();
        p_1[9] = 0.0;
        var score = p_1[6] + p_1[7] + p_1[8];
        // Inline function 'kotlin.math.abs' call
        if (Math.abs(score) < c.minBack_1) {
          // Inline function 'kotlin.math.abs' call
          var tmp$ret$15 = Math.abs(score);
          return raw.copy$default_hswmhx_k$('HEAD_ONLY', 'BACK_WEAK', VOID, 0, null, VOID, tmp$ret$15, p_1);
        }
        // Inline function 'kotlin.math.abs' call
        var tmp$ret$16 = Math.abs(score);
        return raw.copy$default_hswmhx_k$(VOID, VOID, VOID, VOID, VOID, VOID, u(this, tmp$ret$16), p_1);
      }
      return raw;
    }
    if (!(raw.why_1 === 'HEAD_WEAK') && !(raw.why_1 === 'HEAD_CONFLICT'))
      return raw;
    var r0 = decide$root(f, 0);
    var r1 = decide$root(f, 1);
    var tmp_7 = 0;
    var tmp_8 = new Float64Array(2);
    while (tmp_7 < 2) {
      var tmp_9 = tmp_7;
      tmp_8[tmp_9] = decide$taper(f, tmp_9);
      tmp_7 = tmp_7 + 1 | 0;
    }
    var shoulders = tmp_8;
    var support = new Float64Array(2);
    var inductionVariable_1 = 0;
    if (inductionVariable_1 <= 1)
      do {
        var s = inductionVariable_1;
        inductionVariable_1 = inductionVariable_1 + 1 | 0;
        var j_0 = 6 + imul(21, s) | 0;
        var k_0 = 14 + imul(3, s) | 0;
        var tmp15 = z[j_0 + 7 | 0] - f[k_0];
        // Inline function 'kotlin.math.hypot' call
        var y = z[j_0 + 8 | 0] - f[k_0 + 1 | 0];
        var same = hypot(tmp15, y) / f[7];
        var loc = decide$location(f, len, s, z[j_0 + 7 | 0], z[j_0 + 8 | 0]);
        var tmp_10 = u(this, (0.18 - loc) / 0.075);
        // Inline function 'kotlin.math.abs' call
        var x_3 = z[j_0 + 9 | 0];
        var tmp$ret$19 = Math.abs(x_3);
        var localized = tmp_10 * u(this, (tmp$ret$19 - 0.08) / 0.13);
        support[s] = localized * u(this, (z[j_0 + 6 | 0] - 0.32) / 0.25) * u(this, (0.14 - same) / 0.09);
      }
       while (inductionVariable_1 <= 1);
    var p_2 = new Float64Array(10);
    var rootVote = r0 - r1;
    var head = rootVote > 0 ? 1 : 0;
    var h = imul(2, head) - 1 | 0;
    var j_1 = 6 + imul(head, 21) | 0;
    var tmp_11;
    var tmp_12;
    var tmp_13;
    var tmp_14;
    var tmp_15;
    // Inline function 'kotlin.math.abs' call
    if (Math.abs(rootVote) > 0.42) {
      tmp_15 = support[head] > 0.45;
    } else {
      tmp_15 = false;
    }
    if (tmp_15) {
      tmp_14 = shoulders[head] > 0.49;
    } else {
      tmp_14 = false;
    }
    if (tmp_14) {
      tmp_13 = z[j_1 + 2 | 0] > 0.25;
    } else {
      tmp_13 = false;
    }
    if (tmp_13) {
      tmp_12 = oldH === 0 || oldH === h;
    } else {
      tmp_12 = false;
    }
    if (tmp_12) {
      tmp_11 = f[32] === 0.0;
    } else {
      tmp_11 = false;
    }
    var agree = tmp_11;
    if (agree) {
      p_2[0] = 0.36 * c.eye_1 * (support[1] - support[0]);
      p_2[1] = 0.42 * c.tail_1 * rootVote;
      p_2[2] = 0.09 * (shoulders[1] - shoulders[0]);
      p_2[3] = 0.09 * (z[29] - z[8]);
      var score_0 = sum_0(take(p_2, 6));
      if (score_0 * h < c.minHead_1)
        return raw;
      var eyeOff = z[j_1 + 9 | 0];
      var shade = f[10];
      p_2[6] = 0.46 * support[head] * coerceIn_0(eyeOff / 0.22, -1.0, 1.0);
      p_2[7] = 0.34 * coerceIn_0(shade / 0.12, -1.0, 1.0) * u(this, (f[11] - 0.46) / 0.3);
      // Inline function 'kotlin.math.sign' call
      var this_0 = p_2[6] + p_2[7];
      var tmp$ret$21 = sign(this_0);
      var d = numberToInt(tmp$ret$21);
      var tmp_16;
      var tmp_17;
      if (p_2[6] * p_2[7] < 0) {
        // Inline function 'kotlin.math.abs' call
        var x_4 = p_2[7];
        tmp_17 = Math.abs(x_4) > 0.13;
      } else {
        tmp_17 = false;
      }
      if (tmp_17) {
        tmp_16 = true;
      } else {
        tmp_16 = (!(oldD === 0) && !(oldD === d));
      }
      var conflict = tmp_16;
      var tmp_18;
      if (!conflict) {
        // Inline function 'kotlin.math.abs' call
        var x_5 = p_2[6] + p_2[7];
        tmp_18 = Math.abs(x_5) >= c.minBack_1;
      } else {
        tmp_18 = false;
      }
      var pass = tmp_18;
      var tmp_19 = pass ? 'TURN' : 'HEAD_ONLY';
      var tmp_20 = pass ? 'ROOT_EYE' : conflict ? 'BACK_CONFLICT' : 'BACK_WEAK';
      var tmp_21 = pass ? d : 0;
      var tmp_22;
      if (pass) {
        var tmp22 = f[4] * d;
        // Inline function 'kotlin.math.atan2' call
        var x_6 = -f[3] * d;
        tmp_22 = Math.atan2(tmp22, x_6);
      } else {
        tmp_22 = null;
      }
      var tmp_23 = tmp_22;
      // Inline function 'kotlin.math.abs' call
      var tmp$ret$25 = Math.abs(score_0);
      var tmp_24 = u(this, tmp$ret$25);
      // Inline function 'kotlin.math.abs' call
      var x_7 = p_2[6] + p_2[7];
      var tmp$ret$26 = Math.abs(x_7);
      return new Result(tmp_19, tmp_20, h, tmp_21, tmp_23, tmp_24, u(this, tmp$ret$26), p_2, raw.profile_1);
    }
    var edge = numberToInt(f[32]);
    var tmp_25;
    if (listOf_0([1, 2, 4, 8]).contains_aljjnj_k$(edge)) {
      var tmp26 = f[20];
      // Inline function 'kotlin.math.max' call
      var b_1 = f[21];
      tmp_25 = Math.max(tmp26, b_1) < 0.19;
    } else {
      tmp_25 = false;
    }
    if (tmp_25) {
      var projection;
      switch (edge) {
        case 1:
          projection = -f[3];
          break;
        case 2:
          projection = f[3];
          break;
        case 4:
          projection = -f[4];
          break;
        default:
          projection = f[4];
          break;
      }
      var sign_0 = projection > 0 ? -1 : 1;
      var s_0 = sign_0 === 1 ? 1 : 0;
      var q = 6 + imul(s_0, 21) | 0;
      var t = 6 + imul(1 - s_0 | 0, 21) | 0;
      var headCues = z[q + 2 | 0] - z[t + 2 | 0];
      var eyeDiff = z[q + 6 | 0] - z[t + 6 | 0];
      var tmp_26;
      var tmp_27;
      var tmp_28;
      var tmp_29;
      var tmp_30;
      var tmp_31;
      var tmp_32;
      // Inline function 'kotlin.math.abs' call
      var x_8 = projection;
      if (Math.abs(x_8) > 0.78) {
        tmp_32 = shoulders[s_0] > 0.45;
      } else {
        tmp_32 = false;
      }
      if (tmp_32) {
        tmp_31 = headCues > 0.16;
      } else {
        tmp_31 = false;
      }
      if (tmp_31) {
        tmp_30 = eyeDiff > 0.08;
      } else {
        tmp_30 = false;
      }
      if (tmp_30) {
        tmp_29 = z[q + 6 | 0] > 0.43;
      } else {
        tmp_29 = false;
      }
      if (tmp_29) {
        tmp_28 = decide$location(f, len, s_0, z[q + 7 | 0], z[q + 8 | 0]) < 0.15;
      } else {
        tmp_28 = false;
      }
      if (tmp_28) {
        tmp_27 = raw.parts_1[0] * sign_0 > 0.075;
      } else {
        tmp_27 = false;
      }
      if (tmp_27) {
        tmp_26 = oldH === 0 || oldH === sign_0;
      } else {
        tmp_26 = false;
      }
      if (tmp_26) {
        p_2[0] = sign_0 * 0.34 * c.eye_1 * u(this, eyeDiff / 0.26);
        p_2[2] = sign_0 * 0.06 * shoulders[s_0];
        p_2[3] = sign_0 * 0.21 * u(this, headCues / 0.39);
        // Inline function 'kotlin.math.abs' call
        var x_9 = sum(p_2);
        var tmp$ret$29 = Math.abs(x_9);
        var total = u(this, tmp$ret$29);
        if (total >= c.minHead_1)
          return new Result('HEAD_ONLY', 'CLIPPED_HEAD', sign_0, VOID, VOID, total, VOID, p_2, raw.profile_1);
      }
      return raw.copy$default_hswmhx_k$(VOID, 'CLIPPED_REVIEW');
    }
    return raw;
  };
  var PoseR31_instance;
  function PoseR31_getInstance() {
    return PoseR31_instance;
  }
  function baseline(buffer, n) {
    var a = InstancePose_instance.solve$default_x9audz_k$(buffer, n);
    return joinToString_1(listOf_0([a.reason_1, a.hx_1, a.hy_1, a.side_1, a.eye_1, a.tail_1, a.skin_1, a.fan_1, a.conflict_1, a.get_turn_wov7ie_k$()]), '|');
  }
  function inspect(buffer, n, edge) {
    return PoseR2_instance.measure_vtyjt9_k$(buffer, n, edge);
  }
  function raster(buffer, w, h) {
    return PoseR2_instance.raster$default_x4fii1_k$(buffer, w, h);
  }
  function vote(f, eye, tail, head, back) {
    var a = PoseR2_instance.decide_copoe9_k$(f, new Config(eye, tail, head, back));
    return joinToString_1(listOf_0([a.route_1, a.head_1, a.dorsal_1, a.turn_1, a.headScore_1, a.dorsalScore_1, a.eye_1, a.tail_1, a.shoulder_1, a.eyeSide_1, a.shade_1, a.reason_1]), '|');
  }
  function measure3(p, f) {
    return PoseR3_instance.observe_u77rpk_k$(p, f);
  }
  function vote3(f, z, h, d, why, eye, tail, head, back) {
    var a = PoseR3_instance.decide_lx81c_k$(f, z, h, d, why, new Config(eye, tail, head, back));
    return joinToString_1(listOf_0([a.route_1, a.h_1, a.d_1, a.turn_1, a.sh_1, a.sd_1, a.why_1, a.profile_1, joinToString(a.parts_1, ',')]), '|');
  }
  function vote31(f, z, h, d, why, eye, tail, head, back) {
    var a = PoseR31_instance.decide_lx81c_k$(f, z, h, d, why, new Config(eye, tail, head, back));
    return joinToString_1(listOf_0([a.route_1, a.h_1, a.d_1, a.turn_1, a.sh_1, a.sd_1, a.why_1, a.profile_1, joinToString(a.parts_1, ',')]), '|');
  }
  //region block: post-declaration
  protoOf(InternalHashMap).containsAllEntries_m9iqdx_k$ = containsAllEntries;
  //endregion
  //region block: init
  Unit_instance = new Unit();
  _stableSortingIsSupported = null;
  Companion_instance_1 = new Companion_1();
  Companion_instance_2 = new Companion_2();
  Companion_instance_3 = new Companion_3();
  Companion_instance_4 = new Companion_4();
  EmptyIterator_instance = new EmptyIterator();
  EmptySequence_instance = new EmptySequence();
  NaturalOrderComparator_instance = new NaturalOrderComparator();
  Companion_instance_6 = new Companion_6();
  InstancePose_instance = new InstancePose();
  PoseR2_instance = new PoseR2();
  PoseR3_instance = new PoseR3();
  PoseR31_instance = new PoseR31();
  //endregion
  //region block: exports
  function $jsExportAll$(_) {
    _.baseline = baseline;
    _.inspect = inspect;
    _.raster = raster;
    _.vote = vote;
    _.measure3 = measure3;
    _.vote3 = vote3;
    _.vote31 = vote31;
  }
  $jsExportAll$(_);
  //endregion
  return _;
}(typeof kernel === 'undefined' ? {} : kernel);

module.exports = kernel;
