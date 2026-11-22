from pathlib import Path

import pytest
from PIL import Image
from PIL.TiffImagePlugin import IFDRational

from atlas.photo_metadata import read_metadata,gps_location,display_capture


@pytest.fixture
def photo(tmp_path):
    path=tmp_path/'Aufnahme ü.jpg'
    exif=Image.Exif()
    exif[271]='Testkamera';exif[272]='Modell Eins'
    exif[306]='2026:11:22 12:00:00'
    exif[0x8769]={36867:'2020:05:04 13:12:11',33434:IFDRational(1,125),37500:b'private binary note'}
    exif[0x8825]={1:'N',2:(IFDRational(48),IFDRational(8),IFDRational(14)),
                  3:'E',4:(IFDRational(11),IFDRational(34),IFDRational(32))}
    Image.new('RGB',(80,60),(100,130,160)).save(path,exif=exif)
    return path


def test_capture_gps_and_nested_exif_are_read_from_original(photo):
    stat=photo.stat()
    info=read_metadata(photo,stat.st_size,stat.st_mtime_ns)
    assert info.error is None
    assert info.captured=='2020-05-04T13:12:11'
    assert display_capture(info.captured)=='04.05.2020 13:12:11'
    assert info.location=='48,137222° N · 11,575556° O'
    assert info.coordinates==pytest.approx((48.1372222222,11.5755555556))
    assert any(name=='Kameramodell' and value=='Modell Eins' for _,name,value,_ in info.rows)
    assert any(name=='Aufnahmezeitpunkt' and value=='2020:05:04 13:12:11' for _,name,value,_ in info.rows)
    assert any(name=='Herstellerdaten' and value.startswith('[Binärdaten:') for _,name,value,_ in info.rows)


def test_no_capture_or_gps_is_not_replaced_by_file_date(tmp_path):
    path=tmp_path/'no-exif.png'
    Image.new('RGB',(80,60)).save(path)
    info=read_metadata(path)
    assert info.error is None and info.captured is None and info.location is None
    assert len(info.rows)==3


def test_corrupt_and_changed_files_do_not_return_mismatched_metadata(photo,tmp_path):
    assert read_metadata(photo,0,0).error is not None
    assert read_metadata(photo,0,0).captured is None
    assert read_metadata(photo,0,0).rows==[]
    broken=tmp_path/'broken.jpg';broken.write_bytes(b'not a JPEG')
    assert read_metadata(broken).error is not None
    assert read_metadata(tmp_path/'missing.jpg').error is not None


def test_south_west_and_zero_coordinates_are_valid():
    assert gps_location({1:'S',2:(1,30,0),3:'W',4:(2,0,0)})=='1,500000° S · 2,000000° W'
    assert gps_location({1:'N',2:(0,0,0),3:'E',4:(0,0,0)})=='0,000000° N · 0,000000° O'


@pytest.mark.parametrize('gps',[
    {1:'N',2:(91,0,0),3:'E',4:(1,0,0)},
    {1:'N',2:(1,60,0),3:'E',4:(1,0,0)},
    {1:'N',2:(float('nan'),0,0),3:'E',4:(1,0,0)},
    {2:(1,0,0),3:'E',4:(1,0,0)},
])
def test_invalid_coordinates_are_not_invented(gps):
    assert gps_location(gps) is None


def test_embedded_area_text_needs_no_reverse_geocoding():
    assert gps_location({28:b'ASCII\0\0\0Testgebiet'})=='Testgebiet'
